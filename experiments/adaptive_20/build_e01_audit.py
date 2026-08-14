#!/usr/bin/env python3
"""Build a reproducible qualitative-audit packet from E01 case metrics."""

import csv
import glob
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E01_20260812"
STRATEGIES = ("v2det", "adaptive_ig_e01", "adaptive_risk_e01")


def latest(pattern):
    matches = sorted(glob.glob(str(pattern)))
    if not matches:
        raise FileNotFoundError(pattern)
    return Path(matches[-1])


def load_dialogues(strategy):
    path = latest(OUTPUT / strategy / "dialogues_*.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(row["sample_id"]): row for row in data["dialogues"]}


def load_predictions(strategy, classification):
    path = latest(OUTPUT / strategy / f"diagnosis_details_{classification}_*.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(row["sample_id"]): row for row in data["details"]}


def choose(rows, predicate, selected, count=2, strategy=None):
    candidates = sorted(
        (
            row
            for row in rows
            if predicate(row) and (strategy is None or row["strategy"] == strategy)
        ),
        key=lambda row: (row["strategy"], row["sample_id"]),
    )
    fresh = [row for row in candidates if (row["strategy"], row["sample_id"]) not in selected]
    return fresh[:count]


def main():
    with (OUTPUT / "case_metrics.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row["duplicate_rate"] = float(row["duplicate_rate"])
        for key in (
            "correct_4class",
            "exact_12class",
            "top1_12class",
            "direct_risk_screened",
            "source_risk",
        ):
            row[key] = row[key].strip().lower() in ("1", "true", "yes")

    selected = {}

    def add(reason, predicate, count, strategy=None):
        for row in choose(rows, predicate, selected, count, strategy):
            selected[(row["strategy"], row["sample_id"])] = {
                "reasons": [reason],
                "row": row,
            }

    add("duplicate", lambda row: row["duplicate_rate"] > 0, 3)
    for strategy in STRATEGIES:
        add("4class_error", lambda row: not row["correct_4class"], 1, strategy)
        add("4class_correct_control", lambda row: row["correct_4class"], 1, strategy)
    add("source_risk_screened", lambda row: row["source_risk"] and row["direct_risk_screened"], 3)
    add("source_risk_missed", lambda row: row["source_risk"] and not row["direct_risk_screened"], 3)

    packet = []
    caches = {}
    for item in selected.values():
        row = item["row"]
        strategy = row["strategy"]
        if strategy not in caches:
            caches[strategy] = {
                "dialogues": load_dialogues(strategy),
                "4class": load_predictions(strategy, "4class"),
                "12class": load_predictions(strategy, "12class"),
            }
        cache = caches[strategy]
        sample_id = row["sample_id"]
        dialogue_row = cache["dialogues"][sample_id]
        packet.append({
            "selection_reasons": item["reasons"],
            "strategy": strategy,
            "sample_id": sample_id,
            "metrics": row,
            "ground_truth": {
                "diagnosis_code": dialogue_row["sample"].get("DiagnosisCode"),
                "diagnosis": dialogue_row["sample"].get("Diagnosis"),
                "four_class": dialogue_row["sample"].get("four_class_label"),
                "icd_labels": dialogue_row["sample"].get("icd_clf_label"),
            },
            "prediction_4class": cache["4class"][sample_id].get("prediction"),
            "prediction_12class": cache["12class"][sample_id].get("prediction"),
            "dialogue_history": dialogue_row["dialogue_history"],
        })
    (OUTPUT / "qualitative_audit_packet.json").write_text(
        json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# E01 轨迹人工复核表", "",
        "复核时不得修改原始轨迹。每项填写：Doctor 选问错误 / Patient 不一致 / Verifier 错误 / 指标误判 / 信息不足 / 其他，以及证据句。", "",
        "| # | 选择原因 | 策略 | 病例 | 4类真值→预测 | 12类真值→预测 | 复核归因 | 证据 |", "|---:|---|---|---|---|---|---|---|",
    ]
    for index, item in enumerate(packet, 1):
        truth = item["ground_truth"]
        lines.append(
            f"| {index} | {', '.join(item['selection_reasons'])} | {item['strategy']} | {item['sample_id']} | "
            f"{truth['four_class']} → {item['prediction_4class']} | {truth['icd_labels']} → {item['prediction_12class']} | 待复核 | 待填写 |"
        )
    lines.extend(["", "完整对话见 `qualitative_audit_packet.json`。", ""])
    (OUTPUT / "qualitative_audit.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"audit packet cases={len(packet)}")


if __name__ == "__main__":
    main()
