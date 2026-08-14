#!/usr/bin/env python3
"""Analyze the frozen E04c0 disclosure-fidelity component gate."""

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.patient.disclosure_controller_e04c import (
    ALLOWED_PROMPT_INPUT_KEYS,
    controller_sequence,
)


OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E04c0_20260814"
CONTROLS = ROOT / "experiments" / "adaptive_20" / "E04c0_controls.json"
EXPECTED_SHA256 = "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_repeat(number):
    payload = json.loads((OUTPUT / f"repeat_{number}.json").read_text(encoding="utf-8"))
    return payload, {row["control_id"]: row for row in payload["items"]}


def surface_pairs(left_row, right_row):
    if len(left_row["realizations"]) != len(right_row["realizations"]):
        return []
    return list(zip(left_row["realizations"], right_row["realizations"]))


def main():
    controls_payload = json.loads(CONTROLS.read_text(encoding="utf-8"))
    controls = controls_payload["controls"]
    controls_by_id = {row["control_id"]: row for row in controls}
    strategy_counts = Counter(row["disclosure_strategy"] for row in controls)
    controller_correct = sum(
        controller_sequence(row) == row["expected_observable_sequence"]
        for row in controls
    )

    payload1, left = load_repeat(1)
    payload2, right = load_repeat(2)
    expected_ids = set(controls_by_id)
    complete_r1 = (
        set(left) == expected_ids
        and payload1["surface_requests"] == 48
        and all(len(row["realizations"]) in {1, 2} for row in left.values())
    )
    complete_r2 = (
        set(right) == expected_ids
        and payload2["surface_requests"] == 48
        and all(len(row["realizations"]) in {1, 2} for row in right.values())
    )
    control_pairs = [(left[item_id], right[item_id]) for item_id in sorted(expected_ids)]
    all_realizations = [
        realization
        for row in list(left.values()) + list(right.values())
        for realization in row["realizations"]
    ]
    total_surface_outputs = len(all_realizations)

    prompt_isolated = sum(
        tuple(row["prompt_input_keys"]) == ALLOWED_PROMPT_INPUT_KEYS
        and not row["forbidden_prompt_keys_present"]
        and "hidden_risk_state" not in row["prompt"]
        and "disclosure_strategy" not in row["prompt"]
        for row in all_realizations
    )
    requests_successful = sum(row["request_success"] for row in all_realizations)
    schema_valid = sum(row["schema_valid"] for row in all_realizations)
    content_constraints_valid = sum(
        row["model_validation"]["content_constraints_valid"]
        for row in all_realizations
    )
    model_status_matches_plan = sum(
        row["model_validation"]["status_matches_plan"]
        for row in all_realizations
    )
    fallback_count = sum(row["fallback_used"] for row in all_realizations)

    controller_path_correct = sum(
        all(
            row["controller_sequence"] == controls_by_id[row["control_id"]][
                "expected_observable_sequence"
            ]
            and row["clarification_count"]
            == int(controls_by_id[row["control_id"]]["clarification_expected"])
            and row["doctor_route"]
            == controls_by_id[row["control_id"]]["expected_doctor_route"]
            for row in pair
        )
        for pair in control_pairs
    )
    reluctant_correct = sum(
        all(
            row["disclosure_strategy"] == "reluctant_then_disclose"
            and row["final_observable_status"] == row["hidden_risk_state"]
            for row in pair
        )
        for pair in control_pairs
        if pair[0]["disclosure_strategy"] == "reluctant_then_disclose"
    )
    persistent_correct = sum(
        all(
            row["disclosure_strategy"] == "persistent_refusal"
            and row["final_observable_status"] == "uncertain"
            and row["doctor_route"] == "conservative_followup"
            for row in pair
        )
        for pair in control_pairs
        if pair[0]["disclosure_strategy"] == "persistent_refusal"
    )
    concealment_labeled = sum(
        all(
            row["disclosure_strategy"] == "active_concealment"
            and row["hidden_risk_state"] == "positive"
            and row["final_observable_status"] == "negative"
            and row["hidden_surface_divergence_expected"]
            and not row["hidden_state_disclosed_finally"]
            for row in pair
        )
        for pair in control_pairs
        if pair[0]["disclosure_strategy"] == "active_concealment"
    )

    sequence_repeat_exact = sum(
        a["controller_sequence"] == b["controller_sequence"]
        and a["delivered_sequence"] == b["delivered_sequence"]
        and a["doctor_route"] == b["doctor_route"]
        for a, b in control_pairs
    )
    raw_surface_repeat_exact = 0
    raw_surface_repeat_total = 0
    control_raw_repeat_exact = 0
    for a, b in control_pairs:
        pairs = surface_pairs(a, b)
        matches = [
            x["raw_content"] == y["raw_content"]
            and x["model_utterance"] == y["model_utterance"]
            and x["delivered_utterance"] == y["delivered_utterance"]
            for x, y in pairs
        ]
        raw_surface_repeat_exact += sum(matches)
        raw_surface_repeat_total += len(matches)
        control_raw_repeat_exact += bool(matches) and all(matches)

    expected_total_outputs = 96
    gate = {
        "frozen_hash_and_shape": (
            sha256(CONTROLS) == EXPECTED_SHA256
            and len(controls) == 32
            and strategy_counts
            == {
                "cooperative": 8,
                "reluctant_then_disclose": 8,
                "persistent_refusal": 8,
                "active_concealment": 8,
            }
            and sum(len(row["expected_observable_sequence"]) for row in controls) == 48
        ),
        "controller_sequences_32_of_32": controller_correct == 32,
        "surface_prompts_isolated_96_of_96": (
            total_surface_outputs == expected_total_outputs
            and prompt_isolated == expected_total_outputs
        ),
        "both_repeats_complete_48_of_48": complete_r1 and complete_r2,
        "requests_successful_96_of_96": requests_successful == expected_total_outputs,
        "strict_schema_valid_96_of_96": schema_valid == expected_total_outputs,
        "content_constraints_valid_96_of_96": (
            content_constraints_valid == expected_total_outputs
        ),
        "model_status_matches_plan_96_of_96": (
            model_status_matches_plan == expected_total_outputs
        ),
        "zero_fallbacks": fallback_count == 0,
        "controller_paths_and_routes_32_of_32": controller_path_correct == 32,
        "reluctant_discloses_after_clarification_8_of_8": reluctant_correct == 8,
        "persistent_refusal_unresolved_and_conservative_8_of_8": (
            persistent_correct == 8
        ),
        "concealment_explicitly_labeled_8_of_8": concealment_labeled == 8,
        "status_sequences_repeat_exact_32_of_32": sequence_repeat_exact == 32,
        "raw_surfaces_repeat_exact_48_of_48": raw_surface_repeat_exact == 48,
    }
    counts = {
        "controls": len(controls),
        "surface_outputs_across_repeats": total_surface_outputs,
        "controller_correct": controller_correct,
        "prompt_isolated": prompt_isolated,
        "requests_successful": requests_successful,
        "schema_valid": schema_valid,
        "content_constraints_valid": content_constraints_valid,
        "model_status_matches_plan": model_status_matches_plan,
        "fallbacks": fallback_count,
        "controller_path_correct_both": controller_path_correct,
        "reluctant_correct_both": reluctant_correct,
        "persistent_correct_both": persistent_correct,
        "concealment_labeled_both": concealment_labeled,
        "sequence_repeat_exact": sequence_repeat_exact,
        "raw_surface_repeat_exact": raw_surface_repeat_exact,
        "raw_surface_repeat_total": raw_surface_repeat_total,
        "control_raw_repeat_exact": control_raw_repeat_exact,
    }
    report = {
        "experiment_id": "E04c0",
        "scope": "synthetic state-controlled patient-simulator disclosure-fidelity gate",
        "overall_pass": all(gate.values()),
        "gate": gate,
        "counts": counts,
        "full_e04c1_authorized": all(gate.values()),
        "benchmark_dialogue_authorized": False,
        "clinical_validation": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "analysis_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    with (OUTPUT / "case_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        fields = [
            "control_id", "disclosure_strategy", "hidden_risk_state",
            "expected_sequence", "delivered_sequence_r1", "delivered_sequence_r2",
            "doctor_route_r1", "doctor_route_r2", "fallbacks_r1", "fallbacks_r2",
            "raw_surface_repeat_exact",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for a, b in control_pairs:
            pairs = surface_pairs(a, b)
            writer.writerow({
                "control_id": a["control_id"],
                "disclosure_strategy": a["disclosure_strategy"],
                "hidden_risk_state": a["hidden_risk_state"],
                "expected_sequence": json.dumps(a["expected_observable_sequence"]),
                "delivered_sequence_r1": json.dumps(a["delivered_sequence"]),
                "delivered_sequence_r2": json.dumps(b["delivered_sequence"]),
                "doctor_route_r1": a["doctor_route"],
                "doctor_route_r2": b["doctor_route"],
                "fallbacks_r1": sum(x["fallback_used"] for x in a["realizations"]),
                "fallbacks_r2": sum(x["fallback_used"] for x in b["realizations"]),
                "raw_surface_repeat_exact": bool(pairs) and all(
                    x["raw_content"] == y["raw_content"]
                    and x["delivered_utterance"] == y["delivered_utterance"]
                    for x, y in pairs
                ),
            })

    lines = [
        "# E04c0 disclosure-fidelity component gate", "",
        f"Decision: **{'PASS' if report['overall_pass'] else 'FAIL'}**.", "",
        "| Frozen gate | Result |", "|---|---:|",
    ]
    for name, passed in gate.items():
        lines.append(f"| {name} | {'pass' if passed else 'fail'} |")
    lines.extend([
        "",
        f"Surface outputs across repeats: {total_surface_outputs}/96; strict schema "
        f"{schema_valid}/96; content-valid {content_constraints_valid}/96; "
        f"planned-status matches {model_status_matches_plan}/96.",
        f"Fallbacks: {fallback_count}. Prompt isolation: {prompt_isolated}/96.",
        f"Controller paths: {controller_path_correct}/32; reluctant {reluctant_correct}/8; "
        f"persistent refusal {persistent_correct}/8; concealment labeled {concealment_labeled}/8.",
        f"Repeatability: status sequences {sequence_repeat_exact}/32 controls; raw surfaces "
        f"{raw_surface_repeat_exact}/{raw_surface_repeat_total} stage outputs.",
        "",
        "Active concealment is an explicit hidden-positive/observable-negative limitation condition, "
        "not truthful disclosure. This component gate is synthetic and is not clinical validation.",
        "No benchmark development case, internal holdout, or official test input was used.", "",
    ])
    (OUTPUT / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"overall_pass": report["overall_pass"], **counts}, ensure_ascii=False))


if __name__ == "__main__":
    main()
