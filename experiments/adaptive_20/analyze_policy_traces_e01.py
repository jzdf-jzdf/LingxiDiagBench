#!/usr/bin/env python3
"""Extract E01 adaptive-policy traces and diagnose the inactive stop rule."""

import json
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E01_20260812"
LOG = OUTPUT / "adaptive_ig_e01" / "generation.log"
DIALOGUES = OUTPUT / "adaptive_ig_e01" / "dialogues_adaptive_ig_e01_Qwen3-8B_127.0.0.1_9060_evaluation_cases_20260812_164908.json"
TRACE_PATTERN = re.compile(r"\[Adaptive\]\s+(\{.*\})")


def quantile(values, q):
    values = sorted(values)
    if not values:
        return None
    position = (len(values) - 1) * q
    low = int(position)
    high = min(low + 1, len(values) - 1)
    fraction = position - low
    return values[low] * (1 - fraction) + values[high] * fraction


def would_stop(trace, confidence_threshold, ig_threshold):
    return (
        trace["questions_observed"] >= 3
        and trace["confidence"] >= confidence_threshold
        and trace["best_information_gain"] < ig_threshold
    )


def main():
    traces = []
    for line in LOG.read_text(encoding="utf-8").splitlines():
        match = TRACE_PATTERN.search(line)
        if match:
            traces.append(json.loads(match.group(1)))

    groups = []
    current = []
    for trace in traces:
        if trace["questions_observed"] == 0:
            if current:
                groups.append(current)
            current = [trace]
        else:
            current.append(trace)
    if current:
        groups.append(current)

    dialogue_payload = json.loads(DIALOGUES.read_text(encoding="utf-8"))
    sample_ids = [str(row["sample_id"]) for row in dialogue_payload["dialogues"]]
    if len(groups) != len(sample_ids) or any(len(group) != 6 for group in groups):
        raise RuntimeError(f"unexpected trace shape groups={len(groups)} lengths={[len(g) for g in groups]}")

    cases = dict(zip(sample_ids, groups))
    per_turn = {}
    for turn_index in range(6):
        turn_traces = [group[turn_index] for group in groups]
        confidences = [trace["confidence"] for trace in turn_traces]
        gains = [trace["best_information_gain"] for trace in turn_traces]
        per_turn[str(turn_index + 1)] = {
            "questions_observed_before_selection": turn_index,
            "confidence_median": quantile(confidences, 0.5),
            "confidence_q25": quantile(confidences, 0.25),
            "confidence_q75": quantile(confidences, 0.75),
            "confidence_max": max(confidences),
            "best_ig_median": quantile(gains, 0.5),
            "best_ig_q25": quantile(gains, 0.25),
            "best_ig_q75": quantile(gains, 0.75),
            "best_ig_min": min(gains),
            "selected_topics": dict(sorted(Counter(trace.get("selected_topic") for trace in turn_traces).items())),
        }

    grid = {}
    for confidence_threshold in (0.60, 0.70, 0.80, 0.85):
        for ig_threshold in (0.01, 0.02, 0.03, 0.05):
            question_counts = []
            stopped_ids = []
            for sample_id, group in cases.items():
                stop_trace = next(
                    (trace for trace in group if would_stop(trace, confidence_threshold, ig_threshold)),
                    None,
                )
                if stop_trace is None:
                    question_counts.append(6)
                else:
                    question_counts.append(stop_trace["questions_observed"])
                    stopped_ids.append(sample_id)
            key = f"confidence={confidence_threshold:.2f},ig<{ig_threshold:.2f}"
            grid[key] = {
                "mean_questions_counterfactual": sum(question_counts) / len(question_counts),
                "stopped_cases": len(stopped_ids),
                "stopped_ids": stopped_ids,
            }

    current_stop_ids = [
        sample_id
        for sample_id, group in cases.items()
        if any(would_stop(trace, 0.85, 0.02) for trace in group)
    ]
    report = {
        "experiment_id": "E01",
        "source_log": str(LOG.relative_to(ROOT)),
        "cases": len(groups),
        "traces": len(traces),
        "current_rule": {
            "min_questions": 3,
            "confidence_threshold": 0.85,
            "best_information_gain_below": 0.02,
            "eligible_cases": len(current_stop_ids),
            "eligible_ids": current_stop_ids,
        },
        "per_turn": per_turn,
        "counterfactual_threshold_grid": grid,
        "warning": "The grid is descriptive development analysis, not a selected threshold and not diagnostic evidence.",
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "policy_trace_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# E01 policy trace analysis",
        "",
        f"Extracted {len(traces)} traces from {len(groups)} cases. Under the frozen rule "
        f"(questions ≥3, confidence ≥0.85, best IG <0.02), {len(current_stop_ids)}/20 cases were eligible to stop.",
        "",
        "| Next question | Confidence median [Q1,Q3] | Max confidence | Best IG median [Q1,Q3] | Min best IG | Topic counts |",
        "|---:|---:|---:|---:|---:|---|",
    ]
    for turn, item in per_turn.items():
        lines.append(
            f"| {turn} | {item['confidence_median']:.3f} [{item['confidence_q25']:.3f},{item['confidence_q75']:.3f}] | "
            f"{item['confidence_max']:.3f} | {item['best_ig_median']:.3f} "
            f"[{item['best_ig_q25']:.3f},{item['best_ig_q75']:.3f}] | {item['best_ig_min']:.3f} | "
            f"{item['selected_topics']} |"
        )
    lines.extend([
        "",
        "Interpretation: the confidence requirement, not the IG requirement alone, prevents stopping. "
        "The first two selected topics are identical for every case, showing that the prior dominates before patient-specific evidence accumulates.",
        "",
        "The threshold grid in `policy_trace_summary.json` is descriptive only; no threshold is selected from it.",
        "",
    ])
    (OUTPUT / "policy_trace_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "cases": len(groups),
        "traces": len(traces),
        "current_stop_eligible": len(current_stop_ids),
        "turn1_topics": per_turn["1"]["selected_topics"],
        "turn2_topics": per_turn["2"]["selected_topics"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
