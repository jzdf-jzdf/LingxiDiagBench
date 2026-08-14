#!/usr/bin/env python3
"""Freeze saved E03 open responses plus synthetic E03b0 controls."""

import glob
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
E03 = ROOT / "evaluation_results" / "adaptive_20" / "E03_20260812"
OUTPUT = ROOT / "experiments" / "adaptive_20" / "E03b0_inputs.json"
CONTROLS = ROOT / "experiments" / "adaptive_20" / "E03b0_controls.json"


def first_patient_response(dialogue):
    for line in dialogue.splitlines():
        if line.startswith("患者:") or line.startswith("患者："):
            return line.split(":", 1)[-1].split("：", 1)[-1].strip()
    raise ValueError("dialogue has no patient response")


def main():
    dialogue_files = sorted(glob.glob(str(E03 / "adaptive_ig_intake_e03" / "dialogues_*.json")))
    if len(dialogue_files) != 1:
        raise RuntimeError(f"expected one frozen E03 intake dialogue file, got {dialogue_files}")
    dialogue_payload = json.loads(Path(dialogue_files[0]).read_text(encoding="utf-8"))
    controls = json.loads(CONTROLS.read_text(encoding="utf-8"))
    rows = [
        {
            "item_id": f"dev_{item['sample_id']}",
            "source": "e03_development_open_response",
            "sample_id": str(item["sample_id"]),
            "text": first_patient_response(item["dialogue_history"]),
            "expected": None,
        }
        for item in dialogue_payload["dialogues"]
    ]
    rows.extend({
        "item_id": f"control_{item['control_id']}",
        "source": "synthetic_control",
        "sample_id": None,
        "text": item["text"],
        "expected": item["expected"],
    } for item in controls)
    if len(rows) != 35 or len({row["item_id"] for row in rows}) != 35:
        raise RuntimeError("unexpected E03b0 input shape")
    OUTPUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"items": len(rows), "development": 20, "controls": 15}))


if __name__ == "__main__":
    main()
