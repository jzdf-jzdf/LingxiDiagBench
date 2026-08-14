#!/usr/bin/env python3
"""Generate a descriptive, explicitly post-hoc E03b1 failure audit."""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E03b1_20260814"
INPUTS = ROOT / "experiments" / "adaptive_20" / "E03b0_inputs.json"


def load_repeat(number):
    payload = json.loads((OUTPUT / f"repeat_{number}.json").read_text(encoding="utf-8"))
    return {row["item_id"]: row for row in payload["items"]}


def main():
    left, right = load_repeat(1), load_repeat(2)
    topic_counts, dev_rows, failure_rows = Counter(), [], []
    for item_id in sorted(left):
        a, b = left[item_id], right[item_id]
        x, y = a["extraction"], b["extraction"]
        raw_state_diff = [t for t in x["raw_states"] if x["raw_states"][t] != y["raw_states"][t]]
        canonical_state_diff = [t for t in x["states"] if x["states"][t] != y["states"][t]]
        evidence_diff = [
            {"topic": t, "repeat_1": x["raw_evidence"][t], "repeat_2": y["raw_evidence"][t]}
            for t in x["raw_evidence"] if x["raw_evidence"][t] != y["raw_evidence"][t]
        ]
        issues = []
        if not x["raw_grounding_valid"] or not y["raw_grounding_valid"]:
            issues.append("raw_grounding")
        if x["raw_content"] != y["raw_content"]:
            issues.append("raw_json_repeatability_secondary")
        if raw_state_diff:
            issues.append("raw_state_repeatability")
        if canonical_state_diff:
            issues.append("canonical_state_repeatability")
        if x["positive_topics"] != y["positive_topics"]:
            issues.append("positive_set_repeatability")
        if len(x["positive_topics"]) > 5 or len(y["positive_topics"]) > 5:
            issues.append("over_five_positives")
        row = {
            "item_id": item_id,
            "source": a["source"],
            "issues": issues,
            "raw_grounding_violations_r1": x["raw_grounding_violations"],
            "raw_grounding_violations_r2": y["raw_grounding_violations"],
            "raw_state_diff": raw_state_diff,
            "canonical_state_diff": canonical_state_diff,
            "evidence_diff": evidence_diff,
            "positive_topics_r1": x["positive_topics"],
            "positive_topics_r2": y["positive_topics"],
            "canonicalizations_r1": x["canonicalization_count"],
            "canonicalizations_r2": y["canonicalization_count"],
        }
        if issues:
            failure_rows.append(row)
        if a["source"] == "e03_development_open_response":
            topic_counts.update(x["positive_topics"])
            dev_rows.append({
                "item_id": item_id,
                "positive_topics": x["positive_topics"],
                "positive_evidence": {t: x["evidence"][t] for t in x["positive_topics"]},
            })
    report = {
        "experiment_id": "E03b1",
        "analysis_status": "post_hoc_descriptive_error_analysis",
        "method_or_gate_changed": False,
        "failure_item_count": len(failure_rows),
        "failure_rows": failure_rows,
        "development_topic_positive_counts_repeat_1": dict(topic_counts),
        "development_rows_repeat_1": dev_rows,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "posthoc_error_analysis.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# E03b1 post-hoc descriptive failure audit", "",
        "This audit was generated after the frozen gate decision. It does not alter any E03b1 method, threshold, item, or decision.", "",
        "| Item | Source | Issues | R1 positives | R2 positives |", "|---|---|---|---|---|",
    ]
    for row in failure_rows:
        lines.append(
            f"| {row['item_id']} | {row['source']} | {', '.join(row['issues'])} | "
            f"{', '.join(row['positive_topics_r1']) or 'none'} | {', '.join(row['positive_topics_r2']) or 'none'} |"
        )
    lines.extend(["", "## Development positive-topic counts (repeat 1)", "", "| Topic | Count |", "|---|---:|"])
    for topic, count in sorted(topic_counts.items()):
        lines.append(f"| {topic} | {count} |")
    lines.extend([
        "", "Only frozen E03 development responses and synthetic controls were inspected. Internal holdout and official test data were not used.", ""
    ])
    (OUTPUT / "posthoc_error_analysis.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"failure_item_count": len(failure_rows), "topic_counts": dict(topic_counts)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
