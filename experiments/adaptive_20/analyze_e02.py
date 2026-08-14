#!/usr/bin/env python3
"""Analyze deterministic repeatability and exploratory E02 diagnosis metrics."""

import glob
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT_ID = os.getenv("EVALUATION_EXPERIMENT_ID", "E02")
OUTPUT_NAME = os.getenv("EVALUATION_OUTPUT_NAME", "E02_20260812")
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / OUTPUT_NAME
STRATEGIES = ("v2det", "adaptive_ig_e01")
CLASSIFICATIONS = ("2class", "4class", "12class")


def latest(pattern):
    paths = sorted(glob.glob(str(pattern)))
    if not paths:
        raise FileNotFoundError(pattern)
    return Path(paths[-1])


def load(repeat, strategy, classification):
    path = latest(OUTPUT / f"repeat_{repeat}" / strategy / f"diagnosis_details_{classification}_*.json")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return path, {str(row["sample_id"]): row for row in payload["details"]}


def main():
    report = {
        "experiment_id": EXPERIMENT_ID,
        "purpose": "deterministic verifier repeatability",
        "success_criterion": "100% prediction agreement for all strategies and classifications",
        "strategies": {},
        "overall_pass": True,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    for strategy in STRATEGIES:
        strategy_report = {}
        for classification in CLASSIFICATIONS:
            path1, first = load(1, strategy, classification)
            path2, second = load(2, strategy, classification)
            ids = sorted(set(first) & set(second))
            prediction_discordant = [
                sample_id for sample_id in ids
                if first[sample_id].get("prediction") != second[sample_id].get("prediction")
            ]
            raw_discordant = [
                sample_id for sample_id in ids
                if (
                    first[sample_id].get("content") != second[sample_id].get("content")
                    or first[sample_id].get("reasoning") != second[sample_id].get("reasoning")
                )
            ]
            correct_first = sum(bool(first[sample_id].get("is_correct")) for sample_id in ids)
            correct_second = sum(bool(second[sample_id].get("is_correct")) for sample_id in ids)
            passed = not prediction_discordant and len(first) == len(second) == len(ids)
            report["overall_pass"] = report["overall_pass"] and passed
            strategy_report[classification] = {
                "n": len(ids),
                "repeat_1_file": str(path1.relative_to(ROOT)),
                "repeat_2_file": str(path2.relative_to(ROOT)),
                "prediction_agreement_n": len(ids) - len(prediction_discordant),
                "prediction_agreement_rate": (len(ids) - len(prediction_discordant)) / len(ids) if ids else None,
                "prediction_discordant_ids": prediction_discordant,
                "raw_completion_agreement_n": len(ids) - len(raw_discordant),
                "raw_completion_agreement_rate": (len(ids) - len(raw_discordant)) / len(ids) if ids else None,
                "raw_completion_discordant_ids": raw_discordant,
                "repeat_1_accuracy": correct_first / len(ids) if ids else None,
                "repeat_2_accuracy": correct_second / len(ids) if ids else None,
                "pass": passed,
            }
        report["strategies"][strategy] = strategy_report

    json_path = OUTPUT / "analysis_summary.json"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        f"# {EXPERIMENT_ID} deterministic verifier repeatability",
        "",
        f"Primary decision: **{'PASS' if report['overall_pass'] else 'FAIL'}**.",
        "",
        "| Strategy | Task | n | Prediction agreement | Raw completion agreement | Accuracy R1 / R2 |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for strategy, strategy_report in report["strategies"].items():
        for classification, item in strategy_report.items():
            lines.append(
                f"| {strategy} | {classification} | {item['n']} | "
                f"{item['prediction_agreement_n']}/{item['n']} ({item['prediction_agreement_rate']:.1%}) | "
                f"{item['raw_completion_agreement_n']}/{item['n']} ({item['raw_completion_agreement_rate']:.1%}) | "
                f"{item['repeat_1_accuracy']:.3f} / {item['repeat_2_accuracy']:.3f} |"
            )
    lines.extend([
        "",
        f"{EXPERIMENT_ID} uses only the frozen 20-case development dialogues. The 50-case internal holdout and official test split were not used.",
        "",
    ])
    (OUTPUT / "analysis_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"overall_pass": report["overall_pass"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
