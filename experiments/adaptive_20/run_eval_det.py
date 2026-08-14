#!/usr/bin/env python3
"""Run the official evaluator with the deterministic Patient V3 adapter."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from evaluation import unified_doctor_eval
from src.patient.patient_v3det import Patient as DeterministicPatientV3


_official_loader = unified_doctor_eval._load_patient_class


def _experiment_patient_loader(version):
    if version == "v3det":
        return DeterministicPatientV3
    return _official_loader(version)


unified_doctor_eval._load_patient_class = _experiment_patient_loader
if "v3det" not in unified_doctor_eval.PATIENT_VERSION_CHOICES:
    unified_doctor_eval.PATIENT_VERSION_CHOICES.append("v3det")


if __name__ == "__main__":
    unified_doctor_eval.main()
