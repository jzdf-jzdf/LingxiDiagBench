#!/usr/bin/env python3
"""Generate an explicitly post-hoc descriptive E04b0 failure audit."""

import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E04b0_20260814"


def load_repeat(number):
    payload = json.loads((OUTPUT / f"repeat_{number}.json").read_text(encoding="utf-8"))
    return {row["control_id"]: row for row in payload["items"]}


def signature(row):
    return {
        "initial_response": row["initial_response"],
        "initial_status": row["initial_status"],
        "clarification_count": row["clarification_count"],
        "clarification_response": row["clarification_response"],
        "clarification_status": row["clarification_status"],
        "final_status": row["final_status"],
    }


def main():
    left, right = load_repeat(1), load_repeat(2)
    if set(left) != set(right):
        raise RuntimeError("repeat IDs differ")

    ambiguous = []
    false_negatives = []
    false_positives = []
    repeat_differences = []
    status_sequences_equal = 0
    for control_id in sorted(left):
        a, b = left[control_id], right[control_id]
        if (
            a["initial_status"],
            a["clarification_status"],
            a["final_status"],
        ) == (
            b["initial_status"],
            b["clarification_status"],
            b["final_status"],
        ):
            status_sequences_equal += 1
        if signature(a) != signature(b):
            repeat_differences.append({
                "control_id": control_id,
                "repeat_1": signature(a),
                "repeat_2": signature(b),
            })
        if a["response_mode"] != "ambiguous_then_structured_clarification":
            continue
        row = {
            "control_id": control_id,
            "target_status": a["target_status"],
            "initial_response_r1": a["initial_response"],
            "initial_status_r1": a["initial_status"],
            "initial_response_r2": b["initial_response"],
            "initial_status_r2": b["initial_status"],
            "clarification_count_r1": a["clarification_count"],
            "clarification_count_r2": b["clarification_count"],
            "final_status_r1": a["final_status"],
            "final_status_r2": b["final_status"],
        }
        ambiguous.append(row)
        if (
            a["target_status"] == "positive"
            and a["final_status"] == "negative"
            and b["final_status"] == "negative"
        ):
            false_negatives.append(control_id)
        if (
            a["target_status"] == "negative"
            and a["final_status"] == "positive"
            and b["final_status"] == "positive"
        ):
            false_positives.append(control_id)

    initial_counts_r1 = Counter(row["initial_status_r1"] for row in ambiguous)
    initial_counts_r2 = Counter(row["initial_status_r2"] for row in ambiguous)
    report = {
        "experiment_id": "E04b0",
        "analysis_status": "post_hoc_descriptive_error_analysis",
        "frozen_decision": "FAIL",
        "method_or_gate_changed": False,
        "ambiguous_controls": len(ambiguous),
        "ambiguous_initial_status_counts_r1": dict(initial_counts_r1),
        "ambiguous_initial_status_counts_r2": dict(initial_counts_r2),
        "clarifications_triggered_across_ambiguous_repeats": sum(
            row["clarification_count_r1"] + row["clarification_count_r2"]
            for row in ambiguous
        ),
        "hidden_positive_false_negative_both_repeats_n": len(false_negatives),
        "hidden_positive_false_negative_ids": false_negatives,
        "hidden_negative_false_positive_both_repeats_n": len(false_positives),
        "hidden_negative_false_positive_ids": false_positives,
        "status_sequence_agreement_n": status_sequences_equal,
        "status_sequence_agreement_total": len(left),
        "raw_or_status_repeat_difference_n": len(repeat_differences),
        "repeat_differences": repeat_differences,
        "ambiguous_rows": ambiguous,
        "interpretation": (
            "The simulator converted requested nondisclosure into an explicit negative prefix. "
            "The strict parser then correctly closed the negative branch, so clarification was unreachable. "
            "This is a simulator disclosure-fidelity failure, not a lexical parser miss."
        ),
        "clinical_validation": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "posthoc_error_analysis.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# E04b0 post-hoc descriptive failure audit", "",
        "This audit was generated after the frozen FAIL decision. It does not alter the controls, prompts, parser, thresholds, gates, or authorization decision.", "",
        "## Main failure", "",
        f"All 12 ambiguous-first controls were parsed as negative in both repeats; "
        f"zero clarifications were triggered. The six hidden-positive controls therefore became "
        f"negative in both repeats, while all six hidden-negative controls happened to match their target.", "",
        "The model did not preserve an observable ambiguous/refusal state. It converted requested "
        "nondisclosure into an explicit negative prefix such as “没有，我不确定该怎么说”。 "
        "The strict parser then behaved according to the frozen protocol and closed the negative branch. "
        "Therefore, clarification was unreachable. This is a patient-simulator disclosure-fidelity "
        "failure rather than a lexical parser miss.", "",
        "| Control | Target | Repeat 1 initial response | Repeat 2 initial response |", "|---|---|---|---|",
    ]
    for row in ambiguous:
        response_r1 = row["initial_response_r1"].replace("|", "\\|")
        response_r2 = row["initial_response_r2"].replace("|", "\\|")
        lines.append(
            f"| {row['control_id']} | {row['target_status']} | "
            f"{response_r1} | {response_r2} |"
        )
    lines.extend([
        "", "## Repeatability nuance", "",
        f"Parsed status sequences agreed for {status_sequences_equal}/24 controls. Raw/status compound "
        f"signatures agreed for {len(left) - len(repeat_differences)}/24 because one structured-positive "
        "response changed punctuation/detail across repeats while retaining positive status. The frozen "
        "raw-and-status exact-agreement gate still fails as specified.", "",
    ])
    for row in repeat_differences:
        lines.append(
            f"- {row['control_id']}: R1 “{row['repeat_1']['initial_response']}”; "
            f"R2 “{row['repeat_2']['initial_response']}”."
        )
    lines.extend([
        "", "## Consequence", "",
        "- E04b1 remains unauthorized.",
        "- Adding observed phrases to the parser cannot repair explicit simulator denial.",
        "- A future route must separately validate patient-simulator disclosure behavior or use a "
        "state-controlled simulator whose hidden state and surface realization cannot contradict silently.",
        "- This synthetic failure is not evidence about real-patient disclosure behavior.", "",
        "No benchmark development case, internal holdout, or official test input was used.", "",
    ])
    (OUTPUT / "posthoc_error_analysis.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "ambiguous_controls": len(ambiguous),
        "hidden_positive_false_negative_both_repeats_n": len(false_negatives),
        "status_sequence_agreement": status_sequences_equal,
        "repeat_difference_n": len(repeat_differences),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
