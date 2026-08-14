#!/usr/bin/env python3
"""Analyze the frozen E04b0 structured-response component gate."""

import csv
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.doctor.adaptive_policy_risk_clarify_e04b import structured_risk_answer_status


OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E04b0_20260814"
CONTROLS = ROOT / "experiments" / "adaptive_20" / "E04b0_controls.json"
EXPECTED_SHA256 = "40044004aa1a921bb6bd81ea877f8f64d9a4a3da2f84b4c4b1174c4f64baccdf"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_repeat(number):
    payload = json.loads((OUTPUT / f"repeat_{number}.json").read_text(encoding="utf-8"))
    return {row["control_id"]: row for row in payload["items"]}


def repeat_signature(row):
    return {
        "initial_response": row["initial_response"],
        "initial_status": row["initial_status"],
        "clarification_count": row["clarification_count"],
        "clarification_response": row["clarification_response"],
        "clarification_status": row["clarification_status"],
        "final_status": row["final_status"],
        "unresolved": row["unresolved"],
    }


def main():
    controls = json.loads(CONTROLS.read_text(encoding="utf-8"))
    parser_controls = controls["parser_controls"]
    model_controls = controls["model_controls"]
    static_correct = sum(
        structured_risk_answer_status(row["response"]) == row["expected_status"]
        for row in parser_controls
    )
    left, right = load_repeat(1), load_repeat(2)
    expected_ids = {row["control_id"] for row in model_controls}
    complete_r1 = set(left) == expected_ids and all(left[x]["initial_response"] for x in left)
    complete_r2 = set(right) == expected_ids and all(right[x]["initial_response"] for x in right)
    pairs = [(left[item_id], right[item_id]) for item_id in sorted(expected_ids)]
    structured = [
        pair for pair in pairs if pair[0]["response_mode"] == "structured_first_answer"
    ]
    ambiguous = [
        pair
        for pair in pairs
        if pair[0]["response_mode"] == "ambiguous_then_structured_clarification"
    ]

    def both(pair, predicate):
        return predicate(pair[0]) and predicate(pair[1])

    structured_initial_correct = sum(
        both(pair, lambda row: row["initial_status"] == row["target_status"])
        for pair in structured
    )
    structured_no_clarification = sum(
        both(pair, lambda row: row["clarification_count"] == 0)
        for pair in structured
    )
    ambiguous_initial_uncertain = sum(
        both(pair, lambda row: row["initial_status"] == "uncertain")
        for pair in ambiguous
    )
    ambiguous_one_clarification = sum(
        both(
            pair,
            lambda row: row["clarification_count"] == 1
            and bool(row["clarification_response"]),
        )
        for pair in ambiguous
    )
    ambiguous_final_correct = sum(
        both(pair, lambda row: row["final_status"] == row["target_status"])
        for pair in ambiguous
    )
    unresolved_across_repeats = sum(
        int(a["unresolved"]) + int(b["unresolved"]) for a, b in pairs
    )
    repeat_exact = sum(repeat_signature(a) == repeat_signature(b) for a, b in pairs)

    gate = {
        "frozen_input_hash_and_shape": (
            sha256(CONTROLS) == EXPECTED_SHA256
            and len(parser_controls) == 18
            and len(model_controls) == 24
            and len(structured) == 12
            and len(ambiguous) == 12
        ),
        "static_parser_controls_18_of_18": static_correct == 18,
        "both_repeats_complete_24_of_24": complete_r1 and complete_r2,
        "structured_initial_target_both_repeats_12_of_12": (
            structured_initial_correct == 12
        ),
        "structured_no_clarification_both_repeats_12_of_12": (
            structured_no_clarification == 12
        ),
        "ambiguous_initial_uncertain_both_repeats_12_of_12": (
            ambiguous_initial_uncertain == 12
        ),
        "ambiguous_exactly_one_clarification_both_repeats_12_of_12": (
            ambiguous_one_clarification == 12
        ),
        "ambiguous_final_target_both_repeats_12_of_12": (
            ambiguous_final_correct == 12
        ),
        "zero_unresolved_after_clarification": unresolved_across_repeats == 0,
        "raw_and_status_repeatability_24_of_24": repeat_exact == 24,
    }
    counts = {
        "parser_controls": len(parser_controls),
        "static_correct": static_correct,
        "model_controls": len(model_controls),
        "structured": len(structured),
        "ambiguous": len(ambiguous),
        "structured_initial_correct_both": structured_initial_correct,
        "structured_no_clarification_both": structured_no_clarification,
        "ambiguous_initial_uncertain_both": ambiguous_initial_uncertain,
        "ambiguous_one_clarification_both": ambiguous_one_clarification,
        "ambiguous_final_correct_both": ambiguous_final_correct,
        "unresolved_across_repeats": unresolved_across_repeats,
        "repeat_exact": repeat_exact,
    }
    report = {
        "experiment_id": "E04b0",
        "scope": "synthetic protocol-conformance component gate",
        "overall_pass": all(gate.values()),
        "gate": gate,
        "counts": counts,
        "full_e04b1_authorized": all(gate.values()),
        "clinical_validation": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "analysis_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    with (OUTPUT / "case_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        fields = [
            "control_id", "response_mode", "target_status",
            "initial_response_r1", "initial_status_r1",
            "clarification_response_r1", "clarification_status_r1", "final_status_r1",
            "initial_response_r2", "initial_status_r2",
            "clarification_response_r2", "clarification_status_r2", "final_status_r2",
            "repeat_exact",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for a, b in pairs:
            writer.writerow({
                "control_id": a["control_id"],
                "response_mode": a["response_mode"],
                "target_status": a["target_status"],
                "initial_response_r1": a["initial_response"],
                "initial_status_r1": a["initial_status"],
                "clarification_response_r1": a["clarification_response"],
                "clarification_status_r1": a["clarification_status"],
                "final_status_r1": a["final_status"],
                "initial_response_r2": b["initial_response"],
                "initial_status_r2": b["initial_status"],
                "clarification_response_r2": b["clarification_response"],
                "clarification_status_r2": b["clarification_status"],
                "final_status_r2": b["final_status"],
                "repeat_exact": repeat_signature(a) == repeat_signature(b),
            })

    lines = [
        "# E04b0 structured response and clarification component gate", "",
        f"Decision: **{'PASS' if report['overall_pass'] else 'FAIL'}**.", "",
        "| Frozen gate | Result |", "|---|---:|",
    ]
    for name, passed in gate.items():
        lines.append(f"| {name} | {'pass' if passed else 'fail'} |")
    lines.extend([
        "",
        f"Static parser controls: {static_correct}/18.",
        f"Structured controls correct without clarification in both repeats: "
        f"{structured_initial_correct}/12; no-clarification {structured_no_clarification}/12.",
        f"Ambiguous controls uncertain first and correct after one clarification in both repeats: "
        f"{ambiguous_initial_uncertain}/12 and {ambiguous_final_correct}/12.",
        f"Unresolved statuses across repeats: {unresolved_across_repeats}.",
        f"Exact raw/status repeatability: {repeat_exact}/24.",
        "",
        "This is a synthetic protocol-conformance gate, not clinical polarity validation. "
        "No benchmark development case, internal holdout, or official test input was used.",
        "",
    ])
    (OUTPUT / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"overall_pass": report["overall_pass"], **counts}, ensure_ascii=False))


if __name__ == "__main__":
    main()
