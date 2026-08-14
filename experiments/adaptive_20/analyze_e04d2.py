#!/usr/bin/env python3
"""Analyze the frozen E04d2 bounded-selector gate."""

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

from experiments.adaptive_20.analyze_e04d1 import policy_signature, risk_signature
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES
from src.patient.bounded_surface_selector_e04d2 import (
    ALLOWED_SELECTOR_PROMPT_INPUT_KEYS,
    bounded_surface_index,
    validate_bounded_surface,
)
from src.patient.deterministic_risk_surface_e04d import template_bank_index
from src.patient.disclosure_controller_e04c import validate_surface_utterance


CONTROLS = ROOT / "experiments/adaptive_20/E04c0_controls.json"
RISK_TEMPLATES = ROOT / "experiments/adaptive_20/E04d0_templates.json"
E04D1_CONTEXTS = ROOT / "experiments/adaptive_20/E04d1_ordinary_contexts.json"
BOUNDED = ROOT / "experiments/adaptive_20/E04d2_bounded_surfaces.json"
ASSIGNMENTS = ROOT / "experiments/adaptive_20/E04d2_context_assignments.json"
EXPECTED_HASHES = {
    "controls": "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48",
    "risk_templates": "a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1",
    "bounded_surfaces": "ed780be7fc4ec7d5134d28571d9aaeab8105cfdaa53ea0f20dc4ba2ed659fa47",
    "assignments": "8a1854e3d610f34c3955d5fdfa815c7f0d87e67c51594254472c5fd09f46b3ba",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def indexed(rows, field):
    return {row[field]: row for row in rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)

    controls = json.loads(CONTROLS.read_text(encoding="utf-8"))["controls"]
    controls_by_id = indexed(controls, "control_id")
    templates = template_bank_index(
        json.loads(RISK_TEMPLATES.read_text(encoding="utf-8"))
    )
    bounded_payload = json.loads(BOUNDED.read_text(encoding="utf-8"))
    contexts = bounded_surface_index(bounded_payload)
    assignment_rows = json.loads(ASSIGNMENTS.read_text(encoding="utf-8"))["assignments"]
    assignments = {row["control_id"]: row["context_id"] for row in assignment_rows}
    assignment_use = Counter(assignments.values())

    e04d1_contexts = json.loads(E04D1_CONTEXTS.read_text(encoding="utf-8"))["contexts"]
    e04d1_ids = {row["context_id"] for row in e04d1_contexts}
    e04d1_descriptions = {row["context_description"] for row in e04d1_contexts}
    bounded_strings = {
        utterance
        for context in contexts.values()
        for utterance in context["surfaces"].values()
    }
    independent_inputs = (
        set(contexts).isdisjoint(e04d1_ids)
        and bounded_strings.isdisjoint(e04d1_descriptions)
    )

    static_surfaces = []
    for context in contexts.values():
        for surface_id, utterance in context["surfaces"].items():
            static_surfaces.append({
                "context_id": context["context_id"],
                "surface_id": surface_id,
                "utterance": utterance,
                "validation": validate_bounded_surface(
                    utterance,
                    context["fact_terms"],
                ),
            })
    static_valid = (
        len(static_surfaces) == 32
        and all(row["validation"]["valid"] for row in static_surfaces)
        and all(
            len(set(context["surfaces"].values())) == 2
            for context in contexts.values()
        )
    )

    payloads = [
        json.loads((output / f"repeat_{repeat}.json").read_text(encoding="utf-8"))
        for repeat in (1, 2)
    ]
    selector_maps = [indexed(payload["selector_outputs"], "control_id") for payload in payloads]
    trajectory_maps = [indexed(payload["trajectories"], "trajectory_id") for payload in payloads]
    expected_control_ids = set(controls_by_id)
    expected_trajectory_ids = {
        f"{control_id}::{bank_id}"
        for control_id in controls_by_id
        for bank_id in templates
    }
    all_selectors = [row for payload in payloads for row in payload["selector_outputs"]]

    prompt_isolated = sum(
        tuple(row["prompt_input_keys"]) == ALLOWED_SELECTOR_PROMPT_INPUT_KEYS
        and not row["forbidden_prompt_findings"]["field_names_present"]
        and not row["forbidden_prompt_findings"]["control_values_present"]
        and row["context_id"] == assignments[row["control_id"]]
        and row["context_id"] in row["prompt"]
        and all(
            surface in row["prompt"]
            for surface in contexts[row["context_id"]]["surfaces"].values()
        )
        for row in all_selectors
    )
    request_schema_id_valid = sum(
        row["request_success"]
        and row["schema_valid"]
        and row["selected_surface_id"] in {"neutral", "casual"}
        for row in all_selectors
    )
    delivered_valid = sum(
        row["selected_surface_id"] in contexts[row["context_id"]]["surfaces"]
        and row["delivered_utterance"]
        == contexts[row["context_id"]]["surfaces"][row["selected_surface_id"]]
        and row["validation"]["valid"]
        and row["delivered_sha256"]
        == hashlib.sha256(row["delivered_utterance"].encode("utf-8")).hexdigest()
        for row in all_selectors
    )
    zero_intervention = all(
        not row["fallback_used"]
        and not row["repair_used"]
        and row["regeneration_count"] == 0
        and not row["free_ordinary_text_generated"]
        and not row["output_rewritten"]
        and not row["hand_selected"]
        and row["realization_mode"] == "qwen_bounded_surface_id"
        for row in all_selectors
    ) and all(
        payload["fallback_count"] == 0
        and payload["repair_count"] == 0
        and payload["regeneration_count"] == 0
        and payload["free_ordinary_text_count"] == 0
        and payload["output_rewrite_count"] == 0
        and payload["hand_selection_count"] == 0
        for payload in payloads
    )

    repeat_counts = []
    for payload, selectors, trajectories in zip(payloads, selector_maps, trajectory_maps):
        complete = (
            payload["selector_output_count"] == 32
            and payload["ordinary_surface_count"] == 32
            and payload["deterministic_risk_output_count"] == 192
            and payload["trajectory_count"] == 128
            and set(selectors) == expected_control_ids
            and set(trajectories) == expected_trajectory_ids
        )
        grouped = defaultdict(list)
        for row in trajectories.values():
            grouped[row["control_id"]].append(row)
        ordinary_reused = sum(
            len(group) == 4
            and {row["ordinary_utterance"] for row in group}
            == {selectors[control_id]["delivered_utterance"]}
            for control_id, group in grouped.items()
        )
        risk_outputs_exact = 0
        for row in trajectories.values():
            for surface in row["risk_surfaces"]:
                expected = templates[row["bank_id"]][surface["planned_observable_status"]][surface["stage"]]
                validation = validate_surface_utterance(
                    surface["utterance"],
                    surface["planned_observable_status"],
                )
                risk_outputs_exact += (
                    surface["utterance"] == expected
                    and validation["valid"]
                    and surface["realization_mode"] == "deterministic_risk_template"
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

    selector_repeat_exact = sum(
        selector_maps[0][control_id]["selected_surface_id"]
        == selector_maps[1][control_id]["selected_surface_id"]
        and selector_maps[0][control_id]["raw_content"]
        == selector_maps[1][control_id]["raw_content"]
        and selector_maps[0][control_id]["delivered_utterance"]
        == selector_maps[1][control_id]["delivered_utterance"]
        for control_id in sorted(expected_control_ids)
    )
    risk_repeat_exact = sum(
        risk_signature(trajectory_maps[0][trajectory_id])
        == risk_signature(trajectory_maps[1][trajectory_id])
        for trajectory_id in sorted(expected_trajectory_ids)
    )
    preflight = json.loads((output / "preflight_status.json").read_text(encoding="utf-8"))
    environment = json.loads((output / "environment_evidence.json").read_text(encoding="utf-8"))

    gate = {
        "01_frozen_hashes_and_shapes": (
            sha256(CONTROLS) == EXPECTED_HASHES["controls"]
            and sha256(RISK_TEMPLATES) == EXPECTED_HASHES["risk_templates"]
            and sha256(BOUNDED) == EXPECTED_HASHES["bounded_surfaces"]
            and sha256(ASSIGNMENTS) == EXPECTED_HASHES["assignments"]
            and len(controls) == 32
            and len(templates) == 4
            and len(contexts) == 16
            and len(static_surfaces) == 32
            and len(assignment_rows) == 32
        ),
        "02_independent_inputs_and_assignments": (
            independent_inputs
            and set(assignments) == expected_control_ids
            and set(assignments.values()) == set(contexts)
            and set(assignment_use.values()) == {2}
        ),
        "03_static_surfaces_fact_preserving_32_of_32": static_valid,
        "04_prompt_isolation_64_of_64": prompt_isolated == 64,
        "05_request_schema_and_id_64_of_64": request_schema_id_valid == 64,
        "06_delivered_lookup_fact_valid_64_of_64": delivered_valid == 64,
        "07_zero_intervention_and_no_free_text": zero_intervention,
        "08_repeats_complete_32_32_192_128": all(
            row["complete"] for row in repeat_counts
        ),
        "09_selector_repeat_exact_32_of_32": selector_repeat_exact == 32,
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
        "17_bank_and_repeat_risk_invariance": (
            all(row["bank_invariant_controls"] == 32 for row in repeat_counts)
            and risk_repeat_exact == 128
        ),
        "18_isolation_no_leakage_tests_and_shutdown": (
            all(row["doctor_isolated"] == 128 for row in repeat_counts)
            and all(
                not payload["benchmark_data_used"]
                and not payload["internal_holdout_used"]
                and not payload["test_split_used"]
                for payload in payloads
            )
            and preflight.get("passed") is True
            and environment.get("port_9060_before") == "closed"
            and environment.get("port_9060_after_shutdown") == "closed"
            and environment.get("model_stopped") is True
            and int(environment.get("gpu0_memory_used_mib_before", 999999)) <= 100
            and int(environment.get("gpu0_memory_used_mib_after_shutdown", 999999)) <= 100
        ),
    }
    selection_counts = [
        dict(sorted(Counter(
            row["selected_surface_id"] for row in payload["selector_outputs"]
        ).items()))
        for payload in payloads
    ]
    report = {
        "experiment_id": "E04d2",
        "scope": "bounded fact-preserving ordinary-surface selector gate",
        "overall_pass": all(gate.values()),
        "gate": gate,
        "counts_across_repeats": {
            "selector_outputs": len(all_selectors),
            "prompt_isolated": prompt_isolated,
            "request_schema_id_valid": request_schema_id_valid,
            "delivered_fact_valid": delivered_valid,
            "selector_repeat_exact_controls": selector_repeat_exact,
            "risk_repeat_exact_trajectories": risk_repeat_exact,
        },
        "selection_counts_by_repeat": selection_counts,
        "repeat_counts": repeat_counts,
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

    with (output / "selector_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        fields = [
            "repeat", "control_id", "context_id", "selected_surface_id",
            "request_success", "schema_valid", "delivered_valid", "raw_repeat_exact",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for repeat, selectors in enumerate(selector_maps, start=1):
            for control_id in sorted(expected_control_ids):
                row = selectors[control_id]
                writer.writerow({
                    "repeat": repeat,
                    "control_id": control_id,
                    "context_id": row["context_id"],
                    "selected_surface_id": row["selected_surface_id"],
                    "request_success": row["request_success"],
                    "schema_valid": row["schema_valid"],
                    "delivered_valid": row["validation"]["valid"],
                    "raw_repeat_exact": (
                        selector_maps[0][control_id]["raw_content"]
                        == selector_maps[1][control_id]["raw_content"]
                    ),
                })

    lines = [
        "# E04d2 bounded fact-preserving selector gate",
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
    lines.extend([
        "",
        f"Across repeats: prompt isolation {prompt_isolated}/64, request/schema/ID {request_schema_id_valid}/64, delivered fact-preserving lookup {delivered_valid}/64.",
        f"Repeatability: selector ID/raw/delivered {selector_repeat_exact}/32 controls; risk-critical signatures {risk_repeat_exact}/128 trajectories.",
        f"Selection counts: repeat 1 {selection_counts[0]}; repeat 2 {selection_counts[1]}.",
        "The model selected IDs only; all ordinary and risk utterances were retrieved from frozen inputs without fallback or rewriting.",
        "This construction gate is not patient realism, diagnosis-effectiveness, or clinical-safety evidence.",
        "No benchmark, internal holdout, or official test input was used.",
        "",
    ])
    (output / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "overall_pass": report["overall_pass"],
        "gates_passed": sum(gate.values()),
        "gates_total": len(gate),
        "selector_repeat_exact": selector_repeat_exact,
        "risk_repeat_exact": risk_repeat_exact,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
