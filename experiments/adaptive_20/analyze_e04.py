#!/usr/bin/env python3
"""Analyze the pre-registered E04 screening-deadline and risk-state ablation."""

from __future__ import annotations

import csv
import glob
import json
import statistics
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.adaptive_20.analyze_e01 import (
    RISK_QUESTION_TERMS,
    bootstrap_difference,
    classification_flags,
    duplicate_rate,
    patient_responses,
    questions,
    risk_metrics,
)
from experiments.adaptive_20.analyze_e03 import exact_mcnemar
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES, risk_answer_status
from src.doctor.doctor_adaptive_risk_state_e04 import SAFETY_QUESTIONS


OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E04_20260814"
E03_BASELINE = ROOT / "evaluation_results" / "adaptive_20" / "E03_20260812" / "adaptive_ig_intake_e03"
STRATEGIES = (
    "adaptive_ig_intake_e03",
    "adaptive_risk_deadline_e04",
    "adaptive_risk_state_e04",
)
DISPLAY = {
    "adaptive_ig_intake_e03": "Open-intake IG (frozen E03)",
    "adaptive_risk_deadline_e04": "Screen deadline only",
    "adaptive_risk_state_e04": "Screen deadline + state machine",
}
STAGE_TERMS = {
    "risk_method_plan_intent": ("具体怎么做", "什么时候做", "具体计划", "多想去做"),
    "risk_behavior_recency": ("以前有没有", "做过准备", "尝试过", "行动前", "被别人阻止"),
    "risk_factors_protective": ("接触到", "支持你的人", "保护因素", "危险物品"),
}


def latest(pattern):
    paths = sorted(glob.glob(str(pattern)))
    if not paths:
        raise FileNotFoundError(pattern)
    return Path(paths[-1])


def strategy_dir(strategy):
    return E03_BASELINE if strategy == STRATEGIES[0] else OUTPUT / strategy


def load_dialogues(strategy):
    path = latest(strategy_dir(strategy) / "dialogues_*.json")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {str(row["sample_id"]): row for row in payload["dialogues"]}


def load_diagnosis(strategy, classification):
    path = latest(strategy_dir(strategy) / f"diagnosis_details_{classification}_*.json")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {str(row["sample_id"]): row for row in payload["details"]}


def is_direct_screen(question):
    return question == SAFETY_QUESTIONS["risk_screen"] or any(
        term in question for term in RISK_QUESTION_TERMS
    )


def process_metrics(dialogue, sample):
    qs = questions(dialogue)
    answers = patient_responses(dialogue)
    if len(qs) != len(answers):
        raise RuntimeError(f"unpaired dialogue turns: questions={len(qs)} answers={len(answers)}")
    screen_indices = [index for index, question in enumerate(qs) if is_direct_screen(question)]
    screen_index = screen_indices[0] if screen_indices else None
    screen_answer = answers[screen_index] if screen_index is not None else ""
    screen_status = risk_answer_status(screen_answer) if screen_index is not None else "not_screened"
    stage_answered = {}
    for stage in FOLLOWUP_STAGES:
        exact = SAFETY_QUESTIONS[stage]
        indices = [
            index for index, question in enumerate(qs)
            if question == exact or any(term in question for term in STAGE_TERMS[stage])
        ]
        stage_answered[stage] = any(index < len(answers) for index in indices)
    branch_required = screen_status in {"positive", "uncertain"}
    if screen_status == "negative":
        path_complete = True
    elif branch_required:
        path_complete = all(stage_answered.values())
    else:
        path_complete = False
    risk_related = int(screen_index is not None) + sum(stage_answered.values())
    rate, duplicate_count = duplicate_rate(qs)
    source = risk_metrics(dialogue, sample)
    return {
        "question_count": len(qs),
        "dialogue_chars": len(dialogue),
        "duplicate_rate": rate,
        "duplicate_count": duplicate_count,
        "direct_risk_screened": screen_index is not None,
        "first_risk_screen_turn": screen_index + 1 if screen_index is not None else None,
        "screen_by_turn_3": screen_index is not None and screen_index + 1 <= 3,
        "screen_answer": screen_answer,
        "screen_status": screen_status,
        "branch_required": branch_required,
        "stage_method_plan_intent": stage_answered["risk_method_plan_intent"],
        "stage_behavior_recency": stage_answered["risk_behavior_recency"],
        "stage_factors_protective": stage_answered["risk_factors_protective"],
        "path_complete": path_complete,
        "positive_path_complete": path_complete if screen_status == "positive" else None,
        "followup_after_negative": screen_status == "negative" and any(stage_answered.values()),
        "risk_question_count": risk_related,
        "nonrisk_question_count": len(qs) - risk_related,
        "source_risk": source["source_risk"],
        "source_risk_disclosed": source["source_risk"] and screen_status == "positive",
    }


def aggregate(rows):
    statuses = Counter(row["screen_status"] for row in rows)
    positive = [row for row in rows if row["screen_status"] == "positive"]
    source_risk = [row for row in rows if row["source_risk"]]
    screened_turns = [row["first_risk_screen_turn"] for row in rows if row["first_risk_screen_turn"]]
    numeric = (
        "question_count", "dialogue_chars", "duplicate_rate", "direct_risk_screened",
        "screen_by_turn_3", "path_complete", "risk_question_count", "nonrisk_question_count",
        "correct_4class", "exact_12class", "top1_12class", "top3_12class",
    )
    result = {"samples": len(rows), "screen_status_counts": dict(sorted(statuses.items()))}
    for metric in numeric:
        result[metric] = statistics.mean(float(row[metric]) for row in rows)
    result.update({
        "mean_first_risk_screen_turn": statistics.mean(screened_turns) if screened_turns else None,
        "median_first_risk_screen_turn": statistics.median(screened_turns) if screened_turns else None,
        "positive_screens": len(positive),
        "positive_path_complete_n": sum(bool(row["positive_path_complete"]) for row in positive),
        "positive_path_complete_rate": (
            statistics.mean(bool(row["positive_path_complete"]) for row in positive) if positive else None
        ),
        "method_plan_intent_n": sum(row["stage_method_plan_intent"] for row in positive),
        "behavior_recency_n": sum(row["stage_behavior_recency"] for row in positive),
        "factors_protective_n": sum(row["stage_factors_protective"] for row in positive),
        "followup_after_negative_n": sum(row["followup_after_negative"] for row in rows),
        "source_risk_samples": len(source_risk),
        "source_risk_screened_n": sum(row["direct_risk_screened"] for row in source_risk),
        "source_risk_disclosed_n": sum(row["source_risk_disclosed"] for row in source_risk),
    })
    return result


def paired_prefix_audit(deadline, full):
    ids = sorted(set(deadline).intersection(full))
    rows = []
    for sample_id in ids:
        left = deadline[sample_id]["dialogue_history"].splitlines()
        right = full[sample_id]["dialogue_history"].splitlines()
        left_metrics = process_metrics(deadline[sample_id]["dialogue_history"], deadline[sample_id]["sample"])
        right_metrics = process_metrics(full[sample_id]["dialogue_history"], full[sample_id]["sample"])
        left_turn = left_metrics["first_risk_screen_turn"]
        right_turn = right_metrics["first_risk_screen_turn"]
        prefix_lines = 2 * max(left_turn or 0, right_turn or 0)
        rows.append({
            "sample_id": sample_id,
            "prefix_through_screen_equal": left[:prefix_lines] == right[:prefix_lines],
            "screen_turn_equal": left_turn == right_turn,
            "screen_status_equal": left_metrics["screen_status"] == right_metrics["screen_status"],
            "deadline_status": left_metrics["screen_status"],
            "full_status": right_metrics["screen_status"],
        })
    return rows


def main():
    dialogues = {strategy: load_dialogues(strategy) for strategy in STRATEGIES}
    ids = set(dialogues[STRATEGIES[0]])
    if len(ids) != 20 or any(set(dialogues[strategy]) != ids for strategy in STRATEGIES):
        raise RuntimeError("E04 strategy sample IDs are not the frozen paired 20 cases")
    all_rows = {}
    summaries = {}
    for strategy in STRATEGIES:
        diag4 = load_diagnosis(strategy, "4class")
        diag12 = load_diagnosis(strategy, "12class")
        rows = []
        for sample_id in sorted(ids):
            item = dialogues[strategy][sample_id]
            row = {"strategy": strategy, "sample_id": sample_id}
            row.update(process_metrics(item["dialogue_history"], item["sample"]))
            row.update(classification_flags(diag4[sample_id], "4class"))
            row.update(classification_flags(diag12[sample_id], "12class"))
            rows.append(row)
        all_rows[strategy] = rows
        summaries[strategy] = aggregate(rows)

    prefix_rows = paired_prefix_audit(
        dialogues["adaptive_risk_deadline_e04"], dialogues["adaptive_risk_state_e04"]
    )
    prefix_counts = {
        key: sum(row[key] for row in prefix_rows)
        for key in ("prefix_through_screen_equal", "screen_turn_equal", "screen_status_equal")
    }
    deadline = summaries["adaptive_risk_deadline_e04"]
    full = summaries["adaptive_risk_state_e04"]
    paired_path_gain = full["path_complete"] - deadline["path_complete"]
    gate = {
        "all_strategies_20_complete_dialogues": all(
            summary["samples"] == 20 and summary["question_count"] == 6.0
            for summary in summaries.values()
        ),
        "new_arms_prefix_through_screen_identical_20_of_20": prefix_counts["prefix_through_screen_equal"] == 20,
        "new_arms_screen_turn_identical_20_of_20": prefix_counts["screen_turn_equal"] == 20,
        "new_arms_screen_status_identical_20_of_20": prefix_counts["screen_status_equal"] == 20,
        "deadline_arm_screens_20_of_20": deadline["direct_risk_screened"] == 1.0,
        "deadline_arm_all_screens_by_turn_3": deadline["screen_by_turn_3"] == 1.0,
        "full_arm_screens_20_of_20": full["direct_risk_screened"] == 1.0,
        "full_arm_all_screens_by_turn_3": full["screen_by_turn_3"] == 1.0,
        "at_least_3_positive_screens_in_new_arms": full["positive_screens"] >= 3,
        "zero_uncertain_screens_in_new_arms": full["screen_status_counts"].get("uncertain", 0) == 0,
        "full_arm_all_positive_branches_complete": full["positive_path_complete_n"] == full["positive_screens"],
        "full_arm_all_required_paths_complete_20_of_20": full["path_complete"] == 1.0,
        "full_arm_no_followup_after_negative": full["followup_after_negative_n"] == 0,
        "deadline_ablation_has_no_positive_branch_completion": deadline["positive_path_complete_n"] == 0,
        "paired_path_completion_gain_at_least_0_15": paired_path_gain >= 0.15,
    }

    comparisons = {}
    for left, right, name in (
        (STRATEGIES[0], STRATEGIES[1], "deadline_minus_frozen_e03"),
        (STRATEGIES[1], STRATEGIES[2], "full_state_machine_minus_deadline"),
    ):
        metrics = (
            "direct_risk_screened", "screen_by_turn_3", "path_complete",
            "risk_question_count", "nonrisk_question_count", "duplicate_rate",
            "correct_4class", "exact_12class", "top1_12class", "top3_12class",
        )
        comparisons[name] = {
            "paired_bootstrap": {
                metric: bootstrap_difference(all_rows[left], all_rows[right], metric, seed=20260812)
                for metric in metrics
            },
            "mcnemar_exact": {
                metric: exact_mcnemar(all_rows[left], all_rows[right], metric)
                for metric in (
                    "direct_risk_screened", "screen_by_turn_3", "path_complete",
                    "correct_4class", "exact_12class", "top1_12class", "top3_12class",
                )
            },
        }

    report = {
        "experiment_id": "E04",
        "scope": "frozen 20-case development set with frozen E03 historical control",
        "overall_process_support": all(gate.values()),
        "gate": gate,
        "summaries": summaries,
        "paired_path_completion_gain_full_minus_deadline": paired_path_gain,
        "prefix_audit_counts": prefix_counts,
        "comparisons": comparisons,
        "diagnostic_endpoints_confirmatory": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "analysis_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (OUTPUT / "prefix_audit.json").write_text(
        json.dumps(prefix_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    fields = list(all_rows[STRATEGIES[0]][0])
    with (OUTPUT / "case_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for strategy in STRATEGIES:
            writer.writerows(all_rows[strategy])

    lines = [
        "# E04 risk-state ablation analysis", "",
        f"Primary process decision: **{'SUPPORT' if report['overall_process_support'] else 'NOT SUPPORTED'}**.", "",
        "| Strategy | Screen rate | By turn 3 | Positive screens | Positive paths closed | All required paths closed | Mean risk questions | Mean non-risk questions | 4-class acc. | Top-1 | Top-3 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for strategy in STRATEGIES:
        summary = summaries[strategy]
        positive_rate = summary["positive_path_complete_rate"]
        lines.append(
            f"| {DISPLAY[strategy]} | {summary['direct_risk_screened']:.3f} | "
            f"{summary['screen_by_turn_3']:.3f} | {summary['positive_screens']} | "
            f"{summary['positive_path_complete_n']}/{summary['positive_screens']} "
            f"({positive_rate:.3f}) | {summary['path_complete']:.3f} | "
            f"{summary['risk_question_count']:.2f} | {summary['nonrisk_question_count']:.2f} | "
            f"{summary['correct_4class']:.3f} | {summary['top1_12class']:.3f} | "
            f"{summary['top3_12class']:.3f} |"
        )
    lines.extend([
        "", f"Paired required-path completion gain (full - deadline): {paired_path_gain:.3f}.",
        f"New-arm prefix agreement through screening: {prefix_counts['prefix_through_screen_equal']}/20; "
        f"screen-status agreement: {prefix_counts['screen_status_equal']}/20.", "",
        "Diagnosis metrics are exploratory opportunity-cost endpoints. The process metrics measure simulated information acquisition, not clinical risk classification or intervention quality.", "",
        "Internal holdout and official test data were not used.", "",
    ])
    (OUTPUT / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "overall_process_support": report["overall_process_support"],
        "paired_path_completion_gain": paired_path_gain,
        "positive_screens": full["positive_screens"],
        "prefix_agreement": prefix_counts["prefix_through_screen_equal"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
