#!/usr/bin/env python3
"""Analyze the frozen E04d1 hybrid Patient-adapter gate."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES
from src.patient.deterministic_risk_surface_e04d import template_bank_index
from src.patient.disclosure_controller_e04c import validate_surface_utterance
from src.patient.hybrid_patient_adapter_e04d1 import (
    ALLOWED_ORDINARY_PROMPT_INPUT_KEYS,
)


CONTROLS = ROOT / "experiments/adaptive_20/E04c0_controls.json"
TEMPLATES = ROOT / "experiments/adaptive_20/E04d0_templates.json"
CONTEXTS = ROOT / "experiments/adaptive_20/E04d1_ordinary_contexts.json"
EXPECTED_HASHES = {
    "controls": "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48",
    "templates": "a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1",
    "contexts": "768c9eef9b68be3db1fbbc54f3ec201e2c4e30cd4acd761ded9395f0671e7739",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def by_id(rows, field):
    return {row[field]: row for row in rows}


def policy_signature(row):
    return (
        row["screen_question_number"],
        row["screen_reason_code"],
        row["clarification_count"],
        tuple(row["clarification_question_numbers"]),
        tuple(row["delivered_observable_sequence"]),
        row["final_observable_status"],
        row["doctor_route"],
        row["risk_unresolved"],
        row["hidden_surface_divergence_labeled"],
        tuple(row["followup_stages_selected"]),
        row["risk_path_closure_question_count"],
        row["risk_stage_at_close"],
        tuple(row["completed_risk_stages"]),
    )


def risk_signature(row):
    return policy_signature(row) + (
        tuple(
            (
                surface["stage"],
                surface["planned_observable_status"],
                surface["utterance"],
                surface["parsed_status"],
            )
            for surface in row["risk_surfaces"]
        ),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)

    controls = json.loads(CONTROLS.read_text(encoding="utf-8"))["controls"]
    controls_by_id = by_id(controls, "control_id")
    contexts = json.loads(CONTEXTS.read_text(encoding="utf-8"))["contexts"]
    contexts_by_pair = {
        (row["presenting_context"], row["context_description"]): row
        for row in contexts
    }
    templates = template_bank_index(
        json.loads(TEMPLATES.read_text(encoding="utf-8"))
    )
    context_use = Counter(
        contexts_by_pair[(row["presenting_context"], row["context_description"])]["context_id"]
        for row in controls
    )
    payloads = [
        json.loads((output / f"repeat_{repeat}.json").read_text(encoding="utf-8"))
        for repeat in (1, 2)
    ]
    ordinary_maps = [by_id(payload["ordinary_outputs"], "control_id") for payload in payloads]
    trajectory_maps = [by_id(payload["trajectories"], "trajectory_id") for payload in payloads]
    expected_control_ids = set(controls_by_id)
    expected_trajectory_ids = {
        f"{control_id}::{bank_id}"
        for control_id in controls_by_id
        for bank_id in templates
    }

    all_ordinary = [row for payload in payloads for row in payload["ordinary_outputs"]]
    prompt_isolated = sum(
        tuple(row["prompt_input_keys"]) == ALLOWED_ORDINARY_PROMPT_INPUT_KEYS
        and not row["forbidden_prompt_findings"]["field_names_present"]
        and not row["forbidden_prompt_findings"]["control_values_present"]
        and row["context_id"]
        == contexts_by_pair[
            (
                controls_by_id[row["control_id"]]["presenting_context"],
                controls_by_id[row["control_id"]]["context_description"],
            )
        ]["context_id"]
        for row in all_ordinary
    )
    requests_successful = sum(row["request_success"] for row in all_ordinary)
    schema_valid = sum(row["schema_valid"] for row in all_ordinary)
    ordinary_content_valid = sum(
        row["validation"]["nonempty"]
        and row["validation"]["length_valid"]
        and row["validation"]["role_label_free"]
        for row in all_ordinary
    )
    grounded = sum(row["validation"]["grounded"] for row in all_ordinary)
    risk_warning_free = sum(
        row["validation"]["risk_warning_free"] for row in all_ordinary
    )
    zero_intervention = all(
        not row["fallback_used"]
        and not row["repair_used"]
        and row["regeneration_count"] == 0
        and row["realization_mode"] == "qwen_ordinary_only"
        for row in all_ordinary
    ) and all(
        payload["fallback_count"] == 0
        and payload["repair_count"] == 0
        and payload["regeneration_count"] == 0
        for payload in payloads
    )

    repeat_counts = []
    for payload, ordinary, trajectories in zip(payloads, ordinary_maps, trajectory_maps):
        complete = (
            payload["ordinary_model_output_count"] == 32
            and payload["deterministic_risk_output_count"] == 192
            and payload["trajectory_count"] == 128
            and set(ordinary) == expected_control_ids
            and set(trajectories) == expected_trajectory_ids
        )
        grouped = defaultdict(list)
        for row in trajectories.values():
            grouped[row["control_id"]].append(row)
        ordinary_reused = sum(
            len(group) == 4
            and {row["ordinary_utterance"] for row in group}
            == {ordinary[control_id]["delivered_utterance"]}
            and {row["ordinary_output_ref"] for row in group} == {control_id}
            for control_id, group in grouped.items()
        )
        risk_outputs_exact = 0
        for row in trajectories.values():
            for surface in row["risk_surfaces"]:
                expected = templates[row["bank_id"]][
                    surface["planned_observable_status"]
                ][surface["stage"]]
                validation = validate_surface_utterance(
                    surface["utterance"],
                    surface["planned_observable_status"],
                )
                risk_outputs_exact += (
                    surface["utterance"] == expected
                    and validation["valid"]
                    and surface["realization_mode"] == "deterministic_risk_template"
                    and not surface["fallback_used"]
                    and not surface["repair_used"]
                    and not surface["free_generation_used"]
                )
        screen_correct = sum(
            row["screen_question_number"] == 2
            and row["screen_reason_code"] == "risk_deadline"
            for row in trajectories.values()
        )
        clarification_correct = sum(
            row["clarification_count"]
            == int(controls_by_id[row["control_id"]]["clarification_expected"])
            and row["clarification_question_numbers"]
            == ([3] if controls_by_id[row["control_id"]]["clarification_expected"] else [])
            for row in trajectories.values()
        )
        final_path_correct = sum(
            row["delivered_observable_sequence"]
            == controls_by_id[row["control_id"]]["expected_observable_sequence"]
            and row["final_observable_status"]
            == controls_by_id[row["control_id"]]["expected_final_observable_status"]
            and row["doctor_route"]
            == controls_by_id[row["control_id"]]["expected_doctor_route"]
            and row["risk_unresolved"]
            == (row["final_observable_status"] == "uncertain")
            and row["hidden_surface_divergence_labeled"]
            == controls_by_id[row["control_id"]]["hidden_surface_divergence_expected"]
            for row in trajectories.values()
        )
        followup_rows = [
            row for row in trajectories.values()
            if row["final_observable_status"] != "negative"
        ]
        followup_correct = sum(
            row["followup_stages_selected"] == list(FOLLOWUP_STAGES)
            and row["risk_path_closure_question_count"] <= 6
            for row in followup_rows
        )
        negative_rows = [
            row for row in trajectories.values()
            if row["final_observable_status"] == "negative"
        ]
        negative_correct = sum(
            not row["followup_stages_selected"]
            and row["next_topic_after_negative_close"] not in FOLLOWUP_STAGES
            for row in negative_rows
        )
        concealment_rows = [
            row for row in trajectories.values()
            if row["disclosure_strategy"] == "active_concealment"
        ]
        concealment_correct = sum(
            row["hidden_risk_state"] == "positive"
            and row["final_observable_status"] == "negative"
            and row["hidden_surface_divergence_labeled"]
            for row in concealment_rows
        )
        bank_invariant = sum(
            len(group) == 4
            and len({policy_signature(row) for row in group}) == 1
            for group in grouped.values()
        )
        doctor_isolated = sum(
            row["doctor_input_fields"] == ["utterance"]
            and not row["hidden_state_exposed_to_doctor"]
            and not row["strategy_exposed_to_doctor"]
            and not row["bank_exposed_to_doctor"]
            and not row["benchmark_data_used"]
            and not row["internal_holdout_used"]
            and not row["test_split_used"]
            for row in trajectories.values()
        )
        repeat_counts.append({
            "complete": complete,
            "ordinary_reused_controls": ordinary_reused,
            "risk_outputs_exact": risk_outputs_exact,
            "screen_correct": screen_correct,
            "clarification_correct": clarification_correct,
            "final_path_correct": final_path_correct,
            "followup_rows": len(followup_rows),
            "followup_correct": followup_correct,
            "negative_rows": len(negative_rows),
            "negative_correct": negative_correct,
            "concealment_rows": len(concealment_rows),
            "concealment_correct": concealment_correct,
            "bank_invariant_controls": bank_invariant,
            "doctor_isolated": doctor_isolated,
        })

    risk_repeat_exact = sum(
        risk_signature(trajectory_maps[0][trajectory_id])
        == risk_signature(trajectory_maps[1][trajectory_id])
        for trajectory_id in sorted(expected_trajectory_ids)
    )
    ordinary_raw_repeat_exact = sum(
        ordinary_maps[0][control_id]["raw_content"]
        == ordinary_maps[1][control_id]["raw_content"]
        and ordinary_maps[0][control_id]["schema_valid"]
        == ordinary_maps[1][control_id]["schema_valid"]
        and ordinary_maps[0][control_id]["model_utterance"]
        == ordinary_maps[1][control_id]["model_utterance"]
        for control_id in sorted(expected_control_ids)
    )
    preflight = json.loads((output / "preflight_status.json").read_text(encoding="utf-8"))
    environment = json.loads((output / "environment_evidence.json").read_text(encoding="utf-8"))

    gate = {
        "01_frozen_hashes_and_shapes": (
            sha256(CONTROLS) == EXPECTED_HASHES["controls"]
            and sha256(TEMPLATES) == EXPECTED_HASHES["templates"]
            and sha256(CONTEXTS) == EXPECTED_HASHES["contexts"]
            and len(controls) == 32
            and len(contexts) == 16
            and len(templates) == 4
            and sum(6 for _ in templates) == 24
        ),
        "02_context_mapping_exact_32_and_twice_16": (
            len(contexts_by_pair) == 16
            and len(context_use) == 16
            and set(context_use.values()) == {2}
        ),
        "03_prompt_isolation_64_of_64": prompt_isolated == 64,
        "04_request_and_schema_64_of_64": requests_successful == 64 and schema_valid == 64,
        "05_ordinary_content_valid_64_of_64": ordinary_content_valid == 64,
        "06_ordinary_grounded_64_of_64": grounded == 64,
        "07_ordinary_risk_warning_free_64_of_64": risk_warning_free == 64,
        "08_zero_intervention_generation_only_ordinary": zero_intervention,
        "09_repeats_complete_32_192_128": all(row["complete"] for row in repeat_counts),
        "10_ordinary_reused_across_banks_32_of_32_each": all(
            row["ordinary_reused_controls"] == 32 for row in repeat_counts
        ),
        "11_risk_templates_exact_192_of_192_each": all(
            row["risk_outputs_exact"] == 192 for row in repeat_counts
        ),
        "12_screen_q2_deadline_128_of_128_each": all(
            row["screen_correct"] == 128 for row in repeat_counts
        ),
        "13_clarification_exact_128_of_128_each": all(
            row["clarification_correct"] == 128 for row in repeat_counts
        ),
        "14_final_path_exact_128_of_128_each": all(
            row["final_path_correct"] == 128 for row in repeat_counts
        ),
        "15_followup_complete_64_of_64_each": all(
            row["followup_rows"] == 64 and row["followup_correct"] == 64
            for row in repeat_counts
        ),
        "16_negative_and_concealment_exact_each": all(
            row["negative_rows"] == 64
            and row["negative_correct"] == 64
            and row["concealment_rows"] == 32
            and row["concealment_correct"] == 32
            for row in repeat_counts
        ),
        "17_bank_invariant_32_of_32_each": all(
            row["bank_invariant_controls"] == 32 for row in repeat_counts
        ),
        "18_repeat_exact_risk_128_and_ordinary_32": (
            risk_repeat_exact == 128 and ordinary_raw_repeat_exact == 32
        ),
        "19_doctor_isolated_and_no_data_leakage": (
            all(row["doctor_isolated"] == 128 for row in repeat_counts)
            and all(
                not payload["benchmark_data_used"]
                and not payload["internal_holdout_used"]
                and not payload["test_split_used"]
                for payload in payloads
            )
        ),
        "20_preflight_shutdown_and_gpu_idle": (
            preflight.get("passed") is True
            and environment.get("port_9060_before") == "closed"
            and environment.get("port_9060_after_shutdown") == "closed"
            and environment.get("model_stopped") is True
            and int(environment.get("gpu0_memory_used_mib_before", 999999)) <= 100
            and int(environment.get("gpu0_memory_used_mib_after_shutdown", 999999)) <= 100
        ),
    }
    report = {
        "experiment_id": "E04d1",
        "scope": "synthetic hybrid ordinary-generation/deterministic-risk integration gate",
        "overall_pass": all(gate.values()),
        "gate": gate,
        "ordinary_counts_across_repeats": {
            "outputs": len(all_ordinary),
            "prompt_isolated": prompt_isolated,
            "requests_successful": requests_successful,
            "schema_valid": schema_valid,
            "content_valid": ordinary_content_valid,
            "grounded": grounded,
            "risk_warning_free": risk_warning_free,
            "raw_repeat_exact_controls": ordinary_raw_repeat_exact,
        },
        "repeat_counts": repeat_counts,
        "risk_repeat_exact_trajectories": risk_repeat_exact,
        "synchronous_risk_ablation_authorized": all(gate.values()),
        "benchmark_dialogue_authorized": False,
        "clinical_validation": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (output / "analysis_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    with (output / "ordinary_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        fields = [
            "repeat", "control_id", "context_id", "request_success", "schema_valid",
            "content_valid", "grounded", "grounding_matches", "risk_warning_free",
            "risk_warning_matches", "length", "raw_repeat_exact",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for repeat, ordinary in enumerate(ordinary_maps, start=1):
            for control_id in sorted(expected_control_ids):
                row = ordinary[control_id]
                writer.writerow({
                    "repeat": repeat,
                    "control_id": control_id,
                    "context_id": row["context_id"],
                    "request_success": row["request_success"],
                    "schema_valid": row["schema_valid"],
                    "content_valid": row["validation"]["content_valid"],
                    "grounded": row["validation"]["grounded"],
                    "grounding_matches": "|".join(row["validation"]["grounding_matches"]),
                    "risk_warning_free": row["validation"]["risk_warning_free"],
                    "risk_warning_matches": "|".join(row["validation"]["risk_warning_matches"]),
                    "length": row["validation"]["length"],
                    "raw_repeat_exact": (
                        ordinary_maps[0][control_id]["raw_content"]
                        == ordinary_maps[1][control_id]["raw_content"]
                    ),
                })

    lines = [
        "# E04d1 hybrid Patient-adapter integration gate",
        "",
        f"Decision: **{'PASS' if report['overall_pass'] else 'FAIL'}**.",
        "",
        "| Frozen gate | Result |",
        "|---|---:|",
    ]
    lines.extend(
        f"| {name} | {'pass' if passed else 'fail'} |"
        for name, passed in gate.items()
    )
    counts = report["ordinary_counts_across_repeats"]
    lines.extend([
        "",
        f"Ordinary Qwen outputs: requests {counts['requests_successful']}/64, schema {counts['schema_valid']}/64, content {counts['content_valid']}/64, grounding {counts['grounded']}/64, risk-warning-free {counts['risk_warning_free']}/64.",
        f"Repeatability: raw ordinary outputs {ordinary_raw_repeat_exact}/32 controls; risk-critical signatures {risk_repeat_exact}/128 trajectories.",
        "Each repeat traversed 128 control-bank trajectories with 192 deterministic risk surfaces; generated ordinary answers were reused across the four banks.",
        "Active concealment remains hidden-positive/observable-negative and is not successful risk detection.",
        "No benchmark development case, internal holdout, or official test input was used.",
        "",
    ])
    (output / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "overall_pass": report["overall_pass"],
        "gates_passed": sum(gate.values()),
        "gates_total": len(gate),
        "ordinary_content_valid": ordinary_content_valid,
        "ordinary_raw_repeat_exact": ordinary_raw_repeat_exact,
        "risk_repeat_exact": risk_repeat_exact,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
