#!/usr/bin/env python3
"""Quantify E01 verifier instability on byte-identical dialogue histories."""

import glob
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E01_20260812"
LEFT = "adaptive_ig_e01"
RIGHT = "adaptive_risk_e01"
CLASSIFICATIONS = ("2class", "4class", "12class")


def latest(pattern):
    matches = sorted(glob.glob(str(pattern)))
    if not matches:
        raise FileNotFoundError(pattern)
    return Path(matches[-1])


def keyed_dialogues(strategy):
    path = latest(OUTPUT / strategy / "dialogues_*.json")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return path, {str(row["sample_id"]): row["dialogue_history"] for row in payload["dialogues"]}


def keyed_details(strategy, classification):
    path = latest(OUTPUT / strategy / f"diagnosis_details_{classification}_*.json")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return path, {str(row["sample_id"]): row for row in payload["details"]}


def main():
    left_dialogue_path, left_dialogues = keyed_dialogues(LEFT)
    right_dialogue_path, right_dialogues = keyed_dialogues(RIGHT)
    common = sorted(set(left_dialogues) & set(right_dialogues))
    identical = [sample_id for sample_id in common if left_dialogues[sample_id] == right_dialogues[sample_id]]

    report = {
        "comparison": [LEFT, RIGHT],
        "scope": "E01 exploratory development split only",
        "left_dialogue_file": str(left_dialogue_path.relative_to(ROOT)),
        "right_dialogue_file": str(right_dialogue_path.relative_to(ROOT)),
        "common_dialogues": len(common),
        "byte_identical_dialogues": len(identical),
        "all_dialogues_identical": len(common) == len(identical),
        "classifications": {},
        "interpretation": (
            "Any prediction disagreement on identical dialogue text is measurement noise, "
            "not a policy effect. E01 used verifier temperature 0.6 without a fixed seed."
        ),
    }

    for classification in CLASSIFICATIONS:
        left_path, left = keyed_details(LEFT, classification)
        right_path, right = keyed_details(RIGHT, classification)
        ids = [sample_id for sample_id in identical if sample_id in left and sample_id in right]
        prediction_discordant = [
            sample_id for sample_id in ids if left[sample_id].get("prediction") != right[sample_id].get("prediction")
        ]
        correctness_discordant = [
            sample_id for sample_id in ids if bool(left[sample_id].get("is_correct")) != bool(right[sample_id].get("is_correct"))
        ]
        report["classifications"][classification] = {
            "n": len(ids),
            "left_details_file": str(left_path.relative_to(ROOT)),
            "right_details_file": str(right_path.relative_to(ROOT)),
            "prediction_discordant_n": len(prediction_discordant),
            "prediction_discordance_rate": len(prediction_discordant) / len(ids) if ids else None,
            "prediction_discordant_ids": prediction_discordant,
            "correctness_discordant_n": len(correctness_discordant),
            "correctness_discordance_rate": len(correctness_discordant) / len(ids) if ids else None,
            "correctness_discordant_ids": correctness_discordant,
            "discordant_predictions": [
                {
                    "sample_id": sample_id,
                    LEFT: left[sample_id].get("prediction"),
                    RIGHT: right[sample_id].get("prediction"),
                }
                for sample_id in prediction_discordant
            ],
        }

    json_path = OUTPUT / "verifier_stability.json"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# E01 验证器稳定性检查",
        "",
        f"比较对象：`{LEFT}` 与 `{RIGHT}`。两者 {len(identical)}/{len(common)} 例对话文本完全相同。",
        "",
        "| 任务 | n | 预测不一致 | 正误不一致 |",
        "|---|---:|---:|---:|",
    ]
    for classification in CLASSIFICATIONS:
        item = report["classifications"][classification]
        lines.append(
            f"| {classification} | {item['n']} | "
            f"{item['prediction_discordant_n']} ({item['prediction_discordance_rate']:.1%}) | "
            f"{item['correctness_discordant_n']} ({item['correctness_discordance_rate']:.1%}) |"
        )
    lines.extend([
        "",
        "结论：这些差异只能归因于测量不稳定性，不能解释为问诊策略差异。E01 的诊断指标仅作探索性结果；E02 将固定验证器 seed 并重复评分。",
        "",
    ])
    (OUTPUT / "verifier_stability.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "identical_dialogues": f"{len(identical)}/{len(common)}",
        "discordance": {
            key: value["prediction_discordant_n"]
            for key, value in report["classifications"].items()
        },
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
