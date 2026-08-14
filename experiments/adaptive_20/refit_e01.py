#!/usr/bin/env python3
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.doctor.adaptive_policy_e01 import fit_statistics


data = json.loads((PROJECT_ROOT / "raw_data/LingxiDiag-16K_validation_data.json").read_text(encoding="utf-8"))
evaluation = json.loads((Path(__file__).parent / "evaluation_cases.json").read_text(encoding="utf-8"))
evaluation_ids = {str(sample["patient_id"]) for sample in evaluation}
fitting = [sample for sample in data if str(sample["patient_id"]) not in evaluation_ids]
output = Path(__file__).parent / "policy_stats_e01.json"
output.write_text(json.dumps(fit_statistics(fitting), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"wrote {output}; fitting={len(fitting)} overlap=0")
