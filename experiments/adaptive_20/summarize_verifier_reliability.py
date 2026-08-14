#!/usr/bin/env python3
"""Combine the E01/E02-family reliability evidence into one paper-ready table."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "evaluation_results" / "adaptive_20"
OUTPUT = BASE / "verifier_reliability_summary"


def main():
    experiments = []
    for experiment_id, directory, setting in (
        ("E02", "E02_20260812", "temperature=0.6 + prompt seed"),
        ("E02b", "E02b_20260812", "temperature=0 + prompt seed"),
        ("E02c", "E02c_20260812", "temperature=0 + prompt seed + batch invariance"),
    ):
        path = BASE / directory / "analysis_summary.json"
        if not path.exists():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        experiments.append({
            "experiment_id": experiment_id,
            "setting": setting,
            "overall_pass": payload["overall_pass"],
            "strategies": payload["strategies"],
        })

    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {
        "scope": "20-case development dialogues only",
        "experiments": experiments,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Verifier reliability experiments",
        "",
        "| Experiment | Setting | Strategy | Task | Prediction agreement | Raw-output agreement | Pass |",
        "|---|---|---|---|---:|---:|---:|",
    ]
    for experiment in experiments:
        for strategy, tasks in experiment["strategies"].items():
            for task, item in tasks.items():
                lines.append(
                    f"| {experiment['experiment_id']} | {experiment['setting']} | {strategy} | {task} | "
                    f"{item['prediction_agreement_n']}/{item['n']} ({item['prediction_agreement_rate']:.1%}) | "
                    f"{item['raw_completion_agreement_n']}/{item['n']} ({item['raw_completion_agreement_rate']:.1%}) | "
                    f"{'yes' if item['pass'] else 'no'} |"
                )
    lines.extend([
        "",
        "All entries use frozen E01 development dialogues. Internal holdout and official test data were not used.",
        "",
    ])
    (OUTPUT / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"experiments": [item["experiment_id"] for item in experiments]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
