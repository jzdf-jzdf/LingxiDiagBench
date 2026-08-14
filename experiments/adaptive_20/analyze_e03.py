#!/usr/bin/env python3
"""Analyze E03 process specificity, efficiency and exploratory diagnosis outcomes."""

from __future__ import annotations

import csv
import glob
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path

from experiments.adaptive_20.analyze_e01 import (
    bootstrap_difference,
    classification_flags,
    duplicate_rate,
    questions,
    risk_metrics,
)
from src.doctor.adaptive_policy import TOPICS


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E03_20260812"
STRATEGIES = ("adaptive_ig_paper930_e03", "adaptive_ig_intake_e03")
DISPLAY = {
    "adaptive_ig_paper930_e03": "Adaptive-IG paper930",
    "adaptive_ig_intake_e03": "Open-intake IG",
}
TRACE_PATTERN = re.compile(r"\[Adaptive\]\s+(\{.*\})")


def latest(pattern):
    paths = sorted(glob.glob(str(pattern)))
    if not paths:
        raise FileNotFoundError(pattern)
    return Path(paths[-1])


def shannon_entropy(values):
    values = list(values)
    if not values:
        return 0.0
    counts = Counter(values)
    total = len(values)
    return -sum((count / total) * math.log2(count / total) for count in counts.values())


def group_traces(log_text):
    traces = []
    for line in log_text.splitlines():
        match = TRACE_PATTERN.search(line)
        if match:
            traces.append(json.loads(match.group(1)))
    groups = []
    current = []
    for trace in traces:
        if trace.get("questions_observed") == 0:
            if current:
                groups.append(current)
            current = [trace]
        elif current:
            current.append(trace)
        else:
            raise RuntimeError("trace stream did not begin with questions_observed=0")
    if current:
        groups.append(current)
    return groups


def target_topics(trace_group):
    return [
        trace["selected_topic"]
        for trace in trace_group
        if trace.get("selected_topic") in TOPICS
    ]


def first_target_topic(trace_group):
    topics = target_topics(trace_group)
    return topics[0] if topics else None


def load_diagnosis(strategy_dir, classification):
    path = latest(strategy_dir / f"diagnosis_details_{classification}_*.json")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {str(item["sample_id"]): item for item in payload["details"]}


def exact_mcnemar(rows_a, rows_b, metric):
    by_id_a = {row["sample_id"]: row for row in rows_a}
    by_id_b = {row["sample_id"]: row for row in rows_b}
    ids = sorted(set(by_id_a).intersection(by_id_b))
    a_wrong_b_right = sum(
        not bool(by_id_a[sample_id][metric]) and bool(by_id_b[sample_id][metric])
        for sample_id in ids
    )
    a_right_b_wrong = sum(
        bool(by_id_a[sample_id][metric]) and not bool(by_id_b[sample_id][metric])
        for sample_id in ids
    )
    discordant = a_wrong_b_right + a_right_b_wrong
    if discordant == 0:
        p_value = 1.0
    else:
        tail = sum(
            math.comb(discordant, k) for k in range(min(a_wrong_b_right, a_right_b_wrong) + 1)
        ) / (2 ** discordant)
        p_value = min(1.0, 2 * tail)
    return {
        "n": len(ids),
        "baseline_wrong_intake_right": a_wrong_b_right,
        "baseline_right_intake_wrong": a_right_b_wrong,
        "discordant": discordant,
        "two_sided_exact_p": p_value,
    }


def aggregate(rows):
    first_topics = [row["first_target_topic"] for row in rows if row["first_target_topic"]]
    topic_counts = Counter(first_topics)
    modal_share = max(topic_counts.values()) / len(first_topics) if first_topics else 0.0
    numeric = (
        "question_count",
        "dialogue_chars",
        "duplicate_rate",
        "correct_4class",
        "exact_12class",
        "top1_12class",
        "top3_12class",
        "direct_risk_screened",
        "open_positive_topic_count",
        "stopped_before_budget",
    )
    result = {
        "samples": len(rows),
        "first_target_topic_counts": dict(sorted(topic_counts.items())),
        "distinct_first_target_topics": len(topic_counts),
        "first_target_entropy_bits": shannon_entropy(first_topics),
        "first_target_modal_share": modal_share,
        "distinct_target_sequences": len({row["target_topic_sequence"] for row in rows}),
    }
    for metric in numeric:
        result[metric] = statistics.mean(float(row[metric]) for row in rows)
    source_risk = [row for row in rows if row["source_risk"]]
    result["source_risk_samples"] = len(source_risk)
    result["source_risk_screen_recall"] = (
        statistics.mean(float(row["direct_risk_screened"]) for row in source_risk)
        if source_risk else None
    )
    result["open_positive_topic_coverage"] = statistics.mean(
        row["open_positive_topic_count"] > 0 for row in rows
    )
    return result


def main():
    all_rows = {}
    summaries = {}
    for strategy in STRATEGIES:
        strategy_dir = OUTPUT / strategy
        dialogue_file = latest(strategy_dir / "dialogues_*.json")
        dialogue_payload = json.loads(dialogue_file.read_text(encoding="utf-8"))
        dialogues = dialogue_payload["dialogues"]
        groups = group_traces((strategy_dir / "generation.log").read_text(encoding="utf-8"))
        if len(groups) != len(dialogues):
            raise RuntimeError(
                f"{strategy}: trace groups={len(groups)} dialogues={len(dialogues)}"
            )
        diag4 = load_diagnosis(strategy_dir, "4class")
        diag12 = load_diagnosis(strategy_dir, "12class")
        rows = []
        for item, trace_group in zip(dialogues, groups):
            sample_id = str(item["sample_id"])
            qs = questions(item["dialogue_history"])
            rate, count = duplicate_rate(qs)
            topics = target_topics(trace_group)
            positive_topics = set()
            for trace in trace_group:
                positive_topics.update(trace.get("positive_topics_from_open_intake", []))
            row = {
                "strategy": strategy,
                "sample_id": sample_id,
                "question_count": len(qs),
                "dialogue_chars": len(item["dialogue_history"]),
                "duplicate_rate": rate,
                "duplicate_count": count,
                "first_target_topic": first_target_topic(trace_group),
                "target_topic_sequence": "|".join(topics),
                "target_topic_count": len(topics),
                "open_positive_topics": "|".join(sorted(positive_topics)),
                "open_positive_topic_count": len(positive_topics),
                "stopped_before_budget": len(qs) < 6,
            }
            row.update(risk_metrics(item["dialogue_history"], item["sample"]))
            row.update(classification_flags(diag4[sample_id], "4class"))
            row.update(classification_flags(diag12[sample_id], "12class"))
            rows.append(row)
        all_rows[strategy] = rows
        summaries[strategy] = aggregate(rows)

    baseline, intake = STRATEGIES
    paired_ids = sorted(
        set(row["sample_id"] for row in all_rows[baseline])
        & set(row["sample_id"] for row in all_rows[intake])
    )
    baseline_by_id = {row["sample_id"]: row for row in all_rows[baseline]}
    intake_by_id = {row["sample_id"]: row for row in all_rows[intake]}
    first_topic_differences = sum(
        baseline_by_id[sample_id]["first_target_topic"]
        != intake_by_id[sample_id]["first_target_topic"]
        for sample_id in paired_ids
    )
    paired_first_topic_difference_rate = first_topic_differences / len(paired_ids)
    entropy_difference = (
        summaries[intake]["first_target_entropy_bits"]
        - summaries[baseline]["first_target_entropy_bits"]
    )
    primary = {
        "entropy_difference_bits_intake_minus_baseline": entropy_difference,
        "paired_first_topic_differences": first_topic_differences,
        "paired_first_topic_difference_rate": paired_first_topic_difference_rate,
        "entropy_threshold_bits": 0.50,
        "paired_difference_rate_threshold": 0.25,
        "process_support": (
            entropy_difference >= 0.50
            and paired_first_topic_difference_rate >= 0.25
        ),
    }

    paired_bootstrap = {
        metric: bootstrap_difference(
            all_rows[baseline], all_rows[intake], metric, seed=20260812
        )
        for metric in (
            "question_count",
            "dialogue_chars",
            "duplicate_rate",
            "correct_4class",
            "exact_12class",
            "top1_12class",
            "top3_12class",
            "direct_risk_screened",
        )
    }
    mcnemar = {
        metric: exact_mcnemar(all_rows[baseline], all_rows[intake], metric)
        for metric in ("correct_4class", "exact_12class", "top1_12class", "top3_12class")
    }
    report = {
        "experiment_id": "E03",
        "scope": "frozen 20-case development set",
        "summaries": summaries,
        "primary_process_endpoint": primary,
        "paired_bootstrap": paired_bootstrap,
        "mcnemar_exact": mcnemar,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "analysis_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    fields = list(all_rows[baseline][0].keys())
    with (OUTPUT / "case_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for strategy in STRATEGIES:
            writer.writerows(all_rows[strategy])

    lines = [
        "# E03 analysis summary",
        "",
        f"Primary process decision: **{'SUPPORT' if primary['process_support'] else 'NOT SUPPORTED'}**.",
        "",
        "| Strategy | First-topic entropy | Distinct first topics | Modal share | Distinct sequences | 4-class acc. | 12-class exact | Top-1 | Top-3 | Mean questions | Duplicate rate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for strategy in STRATEGIES:
        summary = summaries[strategy]
        lines.append(
            f"| {DISPLAY[strategy]} | {summary['first_target_entropy_bits']:.3f} | "
            f"{summary['distinct_first_target_topics']} | {summary['first_target_modal_share']:.3f} | "
            f"{summary['distinct_target_sequences']} | {summary['correct_4class']:.3f} | "
            f"{summary['exact_12class']:.3f} | {summary['top1_12class']:.3f} | "
            f"{summary['top3_12class']:.3f} | {summary['question_count']:.2f} | "
            f"{summary['duplicate_rate']:.3f} |"
        )
    lines.extend([
        "",
        f"Entropy difference (intake - baseline): {entropy_difference:.3f} bits "
        f"(threshold >= 0.50). Paired first-topic differences: "
        f"{first_topic_differences}/{len(paired_ids)} "
        f"({paired_first_topic_difference_rate:.1%}; threshold >= 25%).",
        "",
        "Diagnostic endpoints are exploratory development results. Exact McNemar tests and paired bootstrap intervals are in `analysis_summary.json`.",
        "",
        "Internal holdout and official test data were not used.",
        "",
    ])
    (OUTPUT / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "process_support": primary["process_support"],
        "entropy_difference_bits": entropy_difference,
        "paired_first_topic_difference_rate": paired_first_topic_difference_rate,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
