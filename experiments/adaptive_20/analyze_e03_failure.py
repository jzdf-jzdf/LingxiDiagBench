#!/usr/bin/env python3
"""Post-hoc E03 mechanism audit on development artifacts only."""

from __future__ import annotations

import csv
import glob
import json
import statistics
from collections import Counter
from pathlib import Path

from experiments.adaptive_20.analyze_e03 import group_traces, target_topics
from src.doctor.adaptive_policy_intake_e03 import AdaptivePolicy


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E03_20260812"
BASELINE = "adaptive_ig_paper930_e03"
INTAKE = "adaptive_ig_intake_e03"
STATS = ROOT / "experiments" / "adaptive_20" / "policy_stats_paper930.json"


def latest(pattern):
    paths = sorted(glob.glob(str(pattern)))
    if not paths:
        raise FileNotFoundError(pattern)
    return Path(paths[-1])


def first_patient_response(dialogue):
    for line in dialogue.splitlines():
        if line.startswith("患者:") or line.startswith("患者："):
            return line.split(":", 1)[-1].split("：", 1)[-1].strip()
    return ""


def trace_sequences(strategy):
    directory = OUTPUT / strategy
    dialogue_file = latest(directory / "dialogues_*.json")
    dialogues = json.loads(dialogue_file.read_text(encoding="utf-8"))["dialogues"]
    groups = group_traces((directory / "generation.log").read_text(encoding="utf-8"))
    if len(dialogues) != len(groups):
        raise RuntimeError(f"{strategy}: dialogues={len(dialogues)} trace_groups={len(groups)}")
    return {
        str(item["sample_id"]): {
            "dialogue": item["dialogue_history"],
            "sequence": target_topics(group),
        }
        for item, group in zip(dialogues, groups)
    }


def first_divergence(left, right):
    for index, (a, b) in enumerate(zip(left, right), start=1):
        if a != b:
            return index
    if len(left) != len(right):
        return min(len(left), len(right)) + 1
    return None


def main():
    baseline = trace_sequences(BASELINE)
    intake = trace_sequences(INTAKE)
    rows = []
    detected_counter = Counter()
    margins = []
    for sample_id in sorted(intake):
        response = first_patient_response(intake[sample_id]["dialogue"])
        policy = AdaptivePolicy.from_file(STATS)
        policy.observe_open_intake(response)
        detected = sorted(policy.open_positive_topics)
        detected_counter.update(detected)
        candidates = [
            topic for topic in policy.statistics["topics"]
            if topic not in policy.asked_topics
        ]
        ranked = sorted(
            ((topic, policy.information_gain(topic)) for topic in candidates),
            key=lambda item: (-item[1], item[0]),
        )
        margin = ranked[0][1] - ranked[1][1]
        margins.append(margin)
        baseline_sequence = baseline[sample_id]["sequence"]
        intake_sequence = intake[sample_id]["sequence"]
        rows.append({
            "sample_id": sample_id,
            "open_response": response,
            "detected_positive_topics": "|".join(detected),
            "detected_positive_topic_count": len(detected),
            "top_ig_topic_after_open": ranked[0][0],
            "top_ig": ranked[0][1],
            "second_ig_topic_after_open": ranked[1][0],
            "second_ig": ranked[1][1],
            "top2_margin_bits": margin,
            "baseline_sequence": "|".join(baseline_sequence),
            "intake_sequence": "|".join(intake_sequence),
            "first_divergence_target_position": first_divergence(
                baseline_sequence, intake_sequence
            ),
        })

    no_topic_rows = [row for row in rows if row["detected_positive_topic_count"] == 0]
    positive_rows = [row for row in rows if row["detected_positive_topic_count"] > 0]
    sequence_differences = [
        row for row in rows if row["baseline_sequence"] != row["intake_sequence"]
    ]
    divergence_counts = Counter(
        row["first_divergence_target_position"] for row in sequence_differences
    )
    summary = {
        "experiment_id": "E03",
        "analysis_type": "post-hoc development-set mechanism audit",
        "cases": len(rows),
        "open_positive_coverage": len(positive_rows) / len(rows),
        "cases_without_detected_positive_topic": len(no_topic_rows),
        "detected_topic_counts": dict(sorted(detected_counter.items())),
        "detected_depression_cases": detected_counter["depression"],
        "top_ig_after_open_counts": dict(sorted(Counter(
            row["top_ig_topic_after_open"] for row in rows
        ).items())),
        "top2_ig_margin_bits": {
            "min": min(margins),
            "median": statistics.median(margins),
            "max": max(margins),
        },
        "positive_evidence_cases_with_first_topic_change": sum(
            row["detected_positive_topic_count"] > 0
            and row["first_divergence_target_position"] == 1
            for row in rows
        ),
        "full_sequence_difference_cases": len(sequence_differences),
        "first_divergence_target_position_counts": {
            str(key): value for key, value in sorted(divergence_counts.items())
        },
        "manual_review_candidate_ids_no_detected_topic": [
            row["sample_id"] for row in no_topic_rows
        ],
        "interpretation": (
            "Exact keyword evidence was non-empty for most cases but was sleep-heavy; "
            "depression remained the top expected-information-gain topic in every case. "
            "No alias should be added directly from these 20 development responses."
        ),
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "failure_mechanism.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    with (OUTPUT / "failure_mechanism_cases.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# E03 post-hoc failure-mechanism audit",
        "",
        "This is a post-hoc analysis of the frozen 20-case development artifacts. "
        "It does not change the pre-registered E03 decision.",
        "",
        f"- Explicit positive-topic coverage: {len(positive_rows)}/{len(rows)}.",
        f"- No detected topic: {len(no_topic_rows)}/{len(rows)}.",
        f"- Detected topic counts: {dict(sorted(detected_counter.items()))}.",
        f"- Depression detected in the open answer: {detected_counter['depression']}/{len(rows)}.",
        f"- Top IG topic after open answer: {summary['top_ig_after_open_counts']}.",
        f"- Top-vs-second IG margin: min {min(margins):.3f}, median "
        f"{statistics.median(margins):.3f}, max {max(margins):.3f} bits.",
        f"- Full target sequence changed in {len(sequence_differences)}/{len(rows)} cases, "
        f"but first target changed in 0/{len(rows)}.",
        "",
        "The mechanism is representational rather than a total absence of intake information: "
        "the exact-match lexicon recognized mostly sleep, while expressions such as "
        "“提不起劲”, “数数和检查门锁”, and “爸妈往饭里放药” were not mapped to their "
        "candidate concepts. Even when psychosis or risk evidence was recognized, depression "
        "remained the highest expected-information-gain target.",
        "",
        "E03b must not add phrases copied from these 20 responses. Candidate aliases or a "
        "deterministic concept extractor should be derived only from paper930 or a frozen "
        "external ontology, tested before another model run, and evaluated again on development "
        "data while holdout/test remain sealed.",
        "",
    ]
    (OUTPUT / "failure_mechanism.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
