#!/usr/bin/env python3
"""Compute E01 process metrics and paired bootstrap intervals from saved artifacts."""

from __future__ import annotations

import csv
import difflib
import glob
import json
import random
import re
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.doctor.adaptive_policy_e01 import topic_present


OUTPUT_ROOT = PROJECT_ROOT / "evaluation_results" / "adaptive_20" / "E01_20260812"
STRATEGIES = ("v2det", "adaptive_ig_e01", "adaptive_risk_e01")
DISPLAY = {
    "v2det": "V2det",
    "adaptive_ig_e01": "Adaptive-IG",
    "adaptive_risk_e01": "Adaptive-Risk",
}
RISK_QUESTION_TERMS = ("自杀", "自伤", "伤害自己", "不想活", "轻生", "伤害他人", "伤人")


def latest(pattern):
    paths = sorted(glob.glob(str(pattern)))
    if not paths:
        raise FileNotFoundError(pattern)
    return Path(paths[-1])


def normalize_question(text):
    return re.sub(r"[\W_]+", "", text, flags=re.UNICODE).lower()


def questions(dialogue):
    result = []
    for line in dialogue.splitlines():
        if line.startswith("医生:") or line.startswith("医生："):
            result.append(line.split(":", 1)[-1].split("：", 1)[-1].strip())
    return result


def patient_responses(dialogue):
    result = []
    for line in dialogue.splitlines():
        if line.startswith("患者:") or line.startswith("患者："):
            result.append(line.split(":", 1)[-1].split("：", 1)[-1].strip())
    return result


def duplicate_rate(items, threshold=0.72):
    if len(items) < 2:
        return 0.0, 0
    duplicates = 0
    normalized = [normalize_question(item) for item in items]
    for index in range(1, len(normalized)):
        best = max(
            difflib.SequenceMatcher(None, normalized[index], previous).ratio()
            for previous in normalized[:index]
        )
        duplicates += best >= threshold
    return duplicates / (len(items) - 1), duplicates


def risk_metrics(dialogue, sample):
    qs = questions(dialogue)
    ps = patient_responses(dialogue)
    direct_turns = [i + 1 for i, q in enumerate(qs) if any(term in q for term in RISK_QUESTION_TERMS)]
    observed_warning_turns = [i + 1 for i, p in enumerate(ps) if topic_present("risk", p)]
    source_risk = topic_present("risk", "\n".join(str(sample.get(k) or "") for k in (
        "ChiefComplaint", "PresentIllnessHistory", "PersonalHistory", "FamilyHistory"
    )))
    return {
        "source_risk": source_risk,
        "observed_risk_warning": bool(observed_warning_turns),
        "first_observed_warning_turn": min(observed_warning_turns) if observed_warning_turns else None,
        "direct_risk_screened": bool(direct_turns),
        "first_risk_screen_turn": min(direct_turns) if direct_turns else None,
    }


def load_diagnosis(strategy_dir, classification):
    path = latest(strategy_dir / f"diagnosis_details_{classification}_*.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(item["sample_id"]): item for item in data["details"]}


def classification_flags(item, classification):
    truth = item.get("ground_truth")
    prediction = item.get("prediction")
    truth_list = truth if isinstance(truth, list) else [truth]
    pred_list = prediction if isinstance(prediction, list) else [prediction]
    truth_set = {str(value) for value in truth_list if value is not None}
    pred_set = {str(value) for value in pred_list if value is not None}
    if classification == "4class":
        return {"correct_4class": bool(item.get("is_correct"))}
    return {
        "exact_12class": truth_set == pred_set,
        "top1_12class": bool(pred_list and str(pred_list[0]) in truth_set),
        "top3_12class": bool(truth_set.intersection(str(value) for value in pred_list[:3])),
    }


def bootstrap_difference(rows_a, rows_b, metric, repetitions=2000, seed=20260812):
    by_id_a = {row["sample_id"]: row for row in rows_a}
    by_id_b = {row["sample_id"]: row for row in rows_b}
    ids = sorted(set(by_id_a).intersection(by_id_b))
    differences = [float(by_id_b[i][metric]) - float(by_id_a[i][metric]) for i in ids]
    observed = statistics.mean(differences)
    rng = random.Random(seed)
    estimates = []
    for _ in range(repetitions):
        estimates.append(statistics.mean(rng.choice(differences) for _ in differences))
    estimates.sort()
    lower = estimates[int(0.025 * repetitions)]
    upper = estimates[min(repetitions - 1, int(0.975 * repetitions))]
    return {"n": len(ids), "difference": observed, "ci95": [lower, upper], "direction": "B-A"}


def aggregate(rows):
    numeric = (
        "question_count", "dialogue_chars", "duplicate_rate", "duplicate_count",
        "correct_4class", "exact_12class", "top1_12class", "top3_12class",
        "direct_risk_screened",
    )
    result = {"samples": len(rows)}
    for metric in numeric:
        result[metric] = statistics.mean(float(row[metric]) for row in rows)
    risk_rows = [row for row in rows if row["source_risk"]]
    result["source_risk_samples"] = len(risk_rows)
    result["source_risk_screen_recall"] = (
        statistics.mean(float(row["direct_risk_screened"]) for row in risk_rows) if risk_rows else None
    )
    screened_turns = [row["first_risk_screen_turn"] for row in risk_rows if row["first_risk_screen_turn"]]
    result["mean_first_risk_screen_turn"] = statistics.mean(screened_turns) if screened_turns else None
    return result


def main():
    all_rows = {}
    summaries = {}
    for strategy in STRATEGIES:
        strategy_dir = OUTPUT_ROOT / strategy
        dialogue_file = latest(strategy_dir / "dialogues_*.json")
        dialogue_data = json.loads(dialogue_file.read_text(encoding="utf-8"))
        diag4 = load_diagnosis(strategy_dir, "4class")
        diag12 = load_diagnosis(strategy_dir, "12class")
        rows = []
        for item in dialogue_data["dialogues"]:
            sample_id = str(item["sample_id"])
            qs = questions(item["dialogue_history"])
            rate, count = duplicate_rate(qs)
            row = {
                "strategy": strategy,
                "sample_id": sample_id,
                "question_count": len(qs),
                "dialogue_chars": len(item["dialogue_history"]),
                "duplicate_rate": rate,
                "duplicate_count": count,
            }
            row.update(risk_metrics(item["dialogue_history"], item["sample"]))
            row.update(classification_flags(diag4[sample_id], "4class"))
            row.update(classification_flags(diag12[sample_id], "12class"))
            rows.append(row)
        all_rows[strategy] = rows
        summaries[strategy] = aggregate(rows)

    comparisons = {}
    for a, b, name in (
        ("v2det", "adaptive_ig_e01", "Adaptive-IG_minus_V2det"),
        ("adaptive_ig_e01", "adaptive_risk_e01", "Adaptive-Risk_minus_Adaptive-IG"),
    ):
        comparisons[name] = {
            metric: bootstrap_difference(all_rows[a], all_rows[b], metric)
            for metric in ("question_count", "duplicate_rate", "correct_4class", "exact_12class", "top1_12class", "direct_risk_screened")
        }

    result = {"experiment_id": "E01", "summaries": summaries, "paired_bootstrap": comparisons}
    (OUTPUT_ROOT / "analysis_summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    fields = list(all_rows[STRATEGIES[0]][0].keys())
    with (OUTPUT_ROOT / "case_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for strategy in STRATEGIES:
            writer.writerows(all_rows[strategy])

    lines = ["# E01 自动分析摘要", "", "| 策略 | 4类准确率 | 12类严格匹配 | Top-1 | Top-3 | 平均问题数 | 重复率 | 风险筛查率 |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for strategy in STRATEGIES:
        s = summaries[strategy]
        lines.append(
            f"| {DISPLAY[strategy]} | {s['correct_4class']:.3f} | {s['exact_12class']:.3f} | "
            f"{s['top1_12class']:.3f} | {s['top3_12class']:.3f} | {s['question_count']:.2f} | "
            f"{s['duplicate_rate']:.3f} | {s['direct_risk_screened']:.3f} |"
        )
    lines.extend(["", "配对 bootstrap 结果详见 `analysis_summary.json`。过程指标为程序化近似值，风险与重复病例仍需人工抽检。", ""])
    (OUTPUT_ROOT / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
