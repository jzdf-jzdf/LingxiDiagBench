#!/usr/bin/env python3
"""Analyze the frozen E03b1 semantic-extractor gate."""

import json
import statistics
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.doctor.adaptive_policy_e01 import topic_present


OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E03b1_20260814"
INPUTS = ROOT / "experiments" / "adaptive_20" / "E03b0_inputs.json"


def load_repeat(number):
    payload = json.loads((OUTPUT / f"repeat_{number}.json").read_text(encoding="utf-8"))
    return {row["item_id"]: row for row in payload["items"]}


def expected_correct(row):
    expected = row.get("expected") or {}
    states = row["extraction"].get("states", {})
    return all(states.get(topic) == status for topic, status in expected.items())


def main():
    left = load_repeat(1)
    right = load_repeat(2)
    if set(left) != set(right):
        raise RuntimeError("repeat item IDs differ")
    ids = sorted(left)
    rows = [(left[item_id], right[item_id]) for item_id in ids]
    total = len(rows)

    parse_valid = sum(
        a["extraction"]["parse_valid"] and b["extraction"]["parse_valid"]
        for a, b in rows
    )
    raw_grounded = sum(
        a["extraction"]["raw_grounding_valid"]
        and b["extraction"]["raw_grounding_valid"]
        for a, b in rows
    )
    consumed_grounded = sum(
        a["extraction"]["consumed_positive_grounded"]
        and b["extraction"]["consumed_positive_grounded"]
        for a, b in rows
    )
    raw_json_agreement = sum(
        a["extraction"]["raw_content"] == b["extraction"]["raw_content"]
        for a, b in rows
    )
    raw_state_agreement = sum(
        a["extraction"]["raw_states"] == b["extraction"]["raw_states"]
        for a, b in rows
    )
    canonical_state_agreement = sum(
        a["extraction"]["states"] == b["extraction"]["states"]
        for a, b in rows
    )
    positive_agreement = sum(
        a["extraction"]["positive_topics"] == b["extraction"]["positive_topics"]
        for a, b in rows
    )
    canonicalizations = sum(
        a["extraction"]["canonicalization_count"]
        + b["extraction"]["canonicalization_count"]
        for a, b in rows
    )

    controls = [(a, b) for a, b in rows if a["source"] == "synthetic_control"]
    control_correct_r1 = sum(expected_correct(a) for a, _ in controls)
    control_correct_r2 = sum(expected_correct(b) for _, b in controls)
    dev = [(a, b) for a, b in rows if a["source"] == "e03_development_open_response"]
    input_rows = json.loads(INPUTS.read_text(encoding="utf-8"))
    input_text = {row["item_id"]: row["text"] for row in input_rows}

    lexical_coverage = 0
    semantic_coverage = 0
    lexical_empty = []
    recovered = []
    positive_counts = []
    for a, _ in dev:
        text = input_text[a["item_id"]]
        lexical = [topic for topic in a["extraction"]["states"] if topic_present(topic, text)]
        semantic = a["extraction"]["positive_topics"]
        lexical_coverage += bool(lexical)
        semantic_coverage += bool(semantic)
        positive_counts.append(len(semantic))
        if not lexical:
            lexical_empty.append(a["item_id"])
            if semantic:
                recovered.append(a["item_id"])

    control_total = len(controls)
    mean_positive = statistics.mean(positive_counts)
    cases_over_five = sum(count > 5 for count in positive_counts)
    gate = {
        "all_parse_valid": parse_valid == total,
        "all_raw_evidence_grounded": raw_grounded == total,
        "all_consumed_positives_grounded": consumed_grounded == total,
        "raw_state_agreement_100pct": raw_state_agreement == total,
        "canonical_state_agreement_100pct": canonical_state_agreement == total,
        "positive_set_agreement_100pct": positive_agreement == total,
        "zero_canonicalizations": canonicalizations == 0,
        "controls_correct_both_repeats": (
            control_correct_r1 == control_total and control_correct_r2 == control_total
        ),
        "semantic_coverage_not_below_lexical": semantic_coverage >= lexical_coverage,
        "lexical_empty_recovery_at_least_4_of_6": (
            len(lexical_empty) == 6 and len(recovered) >= 4
        ),
        "mean_positive_topics_at_most_3": mean_positive <= 3.0,
        "no_case_over_5_positive_topics": cases_over_five == 0,
    }
    report = {
        "experiment_id": "E03b1",
        "overall_pass": all(gate.values()),
        "gate": gate,
        "secondary_non_gating": {
            "raw_json_agreement": raw_json_agreement,
            "raw_json_total": total,
            "rationale": (
                "Evidence-span spelling is audit-only and is not consumed downstream; "
                "state maps and positive sets remain exact-agreement gates."
            ),
        },
        "counts": {
            "items": total,
            "development": len(dev),
            "controls": control_total,
            "parse_valid_both": parse_valid,
            "raw_grounded_both": raw_grounded,
            "consumed_positive_grounded_both": consumed_grounded,
            "raw_json_agreement_secondary": raw_json_agreement,
            "raw_state_agreement": raw_state_agreement,
            "canonical_state_agreement": canonical_state_agreement,
            "positive_set_agreement": positive_agreement,
            "canonicalizations_across_repeats": canonicalizations,
            "control_correct_r1": control_correct_r1,
            "control_correct_r2": control_correct_r2,
            "lexical_coverage": lexical_coverage,
            "semantic_coverage": semantic_coverage,
            "lexical_empty": len(lexical_empty),
            "lexical_empty_recovered": len(recovered),
            "mean_semantic_positive_topics": mean_positive,
            "cases_over_5_positive_topics": cases_over_five,
        },
        "lexical_empty_ids": lexical_empty,
        "recovered_ids": recovered,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "analysis_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# E03b1 semantic extractor gate",
        "",
        f"Decision: **{'PASS' if report['overall_pass'] else 'FAIL'}**.",
        "",
        "| Gating check | Result |",
        "|---|---:|",
    ]
    for name, passed in gate.items():
        lines.append(f"| {name} | {'pass' if passed else 'fail'} |")
    lines.extend([
        "",
        f"State agreement: raw {raw_state_agreement}/{total}, canonical "
        f"{canonical_state_agreement}/{total}, positive sets {positive_agreement}/{total}.",
        f"Raw JSON agreement (secondary, non-gating): {raw_json_agreement}/{total}.",
        f"Raw grounding: {raw_grounded}/{total}; canonicalizations across repeats: "
        f"{canonicalizations}.",
        f"Controls: {control_correct_r1}/{control_total} and "
        f"{control_correct_r2}/{control_total} correct.",
        f"Development coverage: lexical {lexical_coverage}/20, semantic "
        f"{semantic_coverage}/20; recovered {len(recovered)}/{len(lexical_empty)} lexical-empty cases.",
        f"Mean semantic positives: {mean_positive:.2f}; cases over five: {cases_over_five}.",
        "",
        "Raw JSON equality is descriptive because evidence-span wording is audit-only and "
        "not consumed by the policy. Raw and canonical state maps and the consumed positive "
        "set remain exact-agreement gates.",
        "",
        "Only saved E03 development open responses and frozen synthetic controls were used. "
        "Internal holdout and official test data were not used.",
        "",
    ])
    (OUTPUT / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"overall_pass": report["overall_pass"], **report["counts"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
