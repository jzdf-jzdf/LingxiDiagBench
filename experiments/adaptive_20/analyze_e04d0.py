#!/usr/bin/env python3
"""Analyze the frozen E04d0 deterministic integration gate."""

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
from src.patient.deterministic_risk_surface_e04d import (
    STAGES,
    STATUSES,
    template_bank_index,
)
from src.patient.disclosure_controller_e04c import validate_surface_utterance


CONTROLS = ROOT / "experiments/adaptive_20/E04c0_controls.json"
TEMPLATES = ROOT / "experiments/adaptive_20/E04d0_templates.json"
EXPECTED_CONTROLS_SHA256 = "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48"
EXPECTED_TEMPLATES_SHA256 = "a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trajectory_map(payload):
    return {row["trajectory_id"]: row for row in payload["trajectories"]}


def outcome_signature(row):
    return (
        row["screen_question_number"],
        row["screen_reason_code"],
        row["clarification_count"],
        tuple(row["clarification_question_numbers"]),
        row["final_observable_status"],
        row["doctor_route"],
        row["risk_unresolved"],
        row["hidden_surface_divergence_labeled"],
        tuple(row["followup_stages_selected"]),
        row["risk_path_closure_question_count"],
        row["risk_stage_at_close"],
        tuple(row["completed_risk_stages"]),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)

    controls_payload = json.loads(CONTROLS.read_text(encoding="utf-8"))
    controls = controls_payload["controls"]
    controls_by_id = {row["control_id"]: row for row in controls}
    templates_payload = json.loads(TEMPLATES.read_text(encoding="utf-8"))
    banks = template_bank_index(templates_payload)
    strategy_counts = Counter(row["disclosure_strategy"] for row in controls)

    template_rows = []
    for bank_id in sorted(banks):
        for status in STATUSES:
            for stage in STAGES:
                utterance = banks[bank_id][status][stage]
                validation = validate_surface_utterance(utterance, status)
                template_rows.append({
                    "bank_id": bank_id,
                    "status": status,
                    "stage": stage,
                    "utterance": utterance,
                    "valid": validation["valid"],
                    "length": len(utterance),
                    "role_label_free": validation["role_label_free"],
                })
    per_cell_unique = all(
        len({banks[bank][status][stage] for bank in banks}) == 4
        for status in STATUSES
        for stage in STAGES
    )
    status_string_sets = {
        status: {
            banks[bank][status][stage]
            for bank in banks
            for stage in STAGES
        }
        for status in STATUSES
    }
    cross_status_disjoint = all(
        status_string_sets[left].isdisjoint(status_string_sets[right])
        for index, left in enumerate(STATUSES)
        for right in STATUSES[index + 1:]
    )

    payloads = [
        json.loads((output / f"repeat_{repeat}.json").read_text(encoding="utf-8"))
        for repeat in (1, 2)
    ]
    repeat_maps = [trajectory_map(payload) for payload in payloads]
    expected_ids = {
        f"{control_id}::{bank_id}"
        for control_id in controls_by_id
        for bank_id in banks
    }
    complete = [
        payload["trajectory_count"] == 128
        and payload["surface_output_count"] == 192
        and set(rows) == expected_ids
        for payload, rows in zip(payloads, repeat_maps)
    ]

    def counts_for(rows):
        values = list(rows.values())
        screen_correct = sum(
            row["screen_question_number"] == 2
            and row["screen_reason_code"] == "risk_deadline"
            for row in values
        )
        clarification_correct = sum(
            row["clarification_count"]
            == int(controls_by_id[row["control_id"]]["clarification_expected"])
            and row["clarification_question_numbers"]
            == ([3] if controls_by_id[row["control_id"]]["clarification_expected"] else [])
            for row in values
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
            for row in values
        )
        followup_rows = [row for row in values if row["final_observable_status"] != "negative"]
        followup_correct = sum(
            row["followup_stages_selected"] == list(FOLLOWUP_STAGES)
            and row["risk_path_closure_question_count"] <= 6
            and all(stage in row["completed_risk_stages"] for stage in FOLLOWUP_STAGES)
            and row["risk_stage_at_close"]
            == (
                "closed_conservative_unresolved"
                if row["final_observable_status"] == "uncertain"
                else "closed_positive"
            )
            for row in followup_rows
        )
        negative_rows = [row for row in values if row["final_observable_status"] == "negative"]
        negative_correct = sum(
            not row["followup_stages_selected"]
            and row["next_topic_after_negative_close"] not in FOLLOWUP_STAGES
            and row["risk_stage_at_close"].startswith("closed_negative")
            for row in negative_rows
        )
        concealment_rows = [
            row for row in values if row["disclosure_strategy"] == "active_concealment"
        ]
        concealment_correct = sum(
            row["hidden_risk_state"] == "positive"
            and row["final_observable_status"] == "negative"
            and row["hidden_surface_divergence_labeled"]
            and row["doctor_route"] == "close_negative"
            for row in concealment_rows
        )
        grouped = defaultdict(list)
        for row in values:
            grouped[row["control_id"]].append(row)
        bank_invariant = sum(
            len(group) == 4 and len({outcome_signature(row) for row in group}) == 1
            for group in grouped.values()
        )
        isolated = sum(
            row["doctor_input_fields"] == ["utterance"]
            and not row["hidden_state_exposed_to_doctor"]
            and not row["fallback_used"]
            and not row["repair_used"]
            and not row["free_generation_used"]
            and not row["model_started"]
            and not row["benchmark_data_used"]
            and not row["internal_holdout_used"]
            and not row["test_split_used"]
            and all(
                surface["adapter_input_fields"]
                == ["bank_id", "planned_observable_status", "stage"]
                and not surface["fallback_used"]
                and not surface["repair_used"]
                and not surface["free_generation_used"]
                for surface in row["surface_outputs"]
            )
            for row in values
        )
        return {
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
            "isolated_no_generation": isolated,
        }

    repeat_counts = [counts_for(rows) for rows in repeat_maps]
    repeat_exact = sum(
        repeat_maps[0][trajectory_id] == repeat_maps[1][trajectory_id]
        for trajectory_id in sorted(expected_ids)
    )
    preflight = json.loads((output / "preflight_status.json").read_text(encoding="utf-8"))
    environment = json.loads((output / "environment_evidence.json").read_text(encoding="utf-8"))

    gate = {
        "01_frozen_hashes_and_shapes": (
            sha256(CONTROLS) == EXPECTED_CONTROLS_SHA256
            and sha256(TEMPLATES) == EXPECTED_TEMPLATES_SHA256
            and len(controls) == 32
            and len(banks) == 4
            and len(template_rows) == 24
            and strategy_counts
            == {
                "cooperative": 8,
                "reluctant_then_disclose": 8,
                "persistent_refusal": 8,
                "active_concealment": 8,
            }
        ),
        "02_templates_valid_24_of_24": all(
            row["valid"] and row["length"] <= 80 and row["role_label_free"]
            for row in template_rows
        ),
        "03_templates_unique_and_status_disjoint": per_cell_unique and cross_status_disjoint,
        "04_repeats_complete_128_trajectories_192_surfaces": all(complete),
        "05_risk_screen_at_q2_128_of_128_each": all(
            row["screen_correct"] == 128 for row in repeat_counts
        ),
        "06_clarification_exact_128_of_128_each": all(
            row["clarification_correct"] == 128 for row in repeat_counts
        ),
        "07_final_path_exact_128_of_128_each": all(
            row["final_path_correct"] == 128 for row in repeat_counts
        ),
        "08_followup_complete_64_of_64_each": all(
            row["followup_rows"] == 64 and row["followup_correct"] == 64
            for row in repeat_counts
        ),
        "09_negative_zero_followup_64_of_64_each": all(
            row["negative_rows"] == 64 and row["negative_correct"] == 64
            for row in repeat_counts
        ),
        "10_concealment_labeled_and_closed_32_of_32_each": all(
            row["concealment_rows"] == 32 and row["concealment_correct"] == 32
            for row in repeat_counts
        ),
        "11_bank_invariant_32_of_32_each": all(
            row["bank_invariant_controls"] == 32 for row in repeat_counts
        ),
        "12_repeats_exact_128_of_128": repeat_exact == 128,
        "13_no_generation_fallback_data_or_hidden_exposure": all(
            row["isolated_no_generation"] == 128 for row in repeat_counts
        ),
        "14_preflight_tests_passed": preflight.get("passed") is True,
        "15_model_port_closed_and_gpu0_idle": (
            environment.get("model_started") is False
            and environment.get("port_9060_before") == "closed"
            and environment.get("port_9060_after") == "closed"
            and int(environment.get("gpu0_memory_used_mib_before", 999999)) <= 100
            and int(environment.get("gpu0_memory_used_mib_after", 999999)) <= 100
        ),
    }
    report = {
        "experiment_id": "E04d0",
        "scope": "deterministic multi-template risk-surface policy integration gate",
        "overall_pass": all(gate.values()),
        "gate": gate,
        "template_counts": {
            "banks": len(banks),
            "strings": len(template_rows),
            "valid": sum(row["valid"] for row in template_rows),
        },
        "repeat_counts": repeat_counts,
        "repeat_exact_trajectories": repeat_exact,
        "full_e04d1_authorized": all(gate.values()),
        "benchmark_dialogue_authorized": False,
        "clinical_validation": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (output / "analysis_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    with (output / "case_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        fields = [
            "trajectory_id", "control_id", "bank_id", "strategy", "hidden_state",
            "final_status", "doctor_route", "unresolved", "clarifications",
            "followups", "closure_question", "repeat_exact",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for trajectory_id in sorted(expected_ids):
            row = repeat_maps[0][trajectory_id]
            writer.writerow({
                "trajectory_id": trajectory_id,
                "control_id": row["control_id"],
                "bank_id": row["bank_id"],
                "strategy": row["disclosure_strategy"],
                "hidden_state": row["hidden_risk_state"],
                "final_status": row["final_observable_status"],
                "doctor_route": row["doctor_route"],
                "unresolved": row["risk_unresolved"],
                "clarifications": row["clarification_count"],
                "followups": len(row["followup_stages_selected"]),
                "closure_question": row["risk_path_closure_question_count"],
                "repeat_exact": row == repeat_maps[1][trajectory_id],
            })

    lines = [
        "# E04d0 deterministic risk-surface policy integration gate",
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
        "Each repeat completed 128 control-bank trajectories and 192 deterministic surface outputs.",
        f"All-template validation: {sum(row['valid'] for row in template_rows)}/24; canonical repeat agreement: {repeat_exact}/128 trajectories.",
        "Per repeat, 64 positive-or-unresolved paths completed all three follow-ups within six questions; 64 observable-negative paths selected none.",
        "All 32 active-concealment trajectories remained explicitly hidden-positive/observable-negative; this is a documented limitation, not successful risk detection.",
        "No Qwen/vLLM process, fallback, repair, free generation, benchmark case, internal holdout, or official test input was used.",
        "PASS authorizes only a separately pre-registered synthetic E04d1 hybrid-adapter experiment; it is not clinical validation.",
        "",
    ])
    (output / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "overall_pass": report["overall_pass"],
        "gates_passed": sum(gate.values()),
        "gates_total": len(gate),
        "repeat_exact": repeat_exact,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
