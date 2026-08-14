#!/usr/bin/env python3
"""Expose deterministic Patient V3 without changing the official CLI module."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from evaluation import unified_doctor_eval


if "v3det" not in unified_doctor_eval.PATIENT_VERSION_CHOICES:
    unified_doctor_eval.PATIENT_VERSION_CHOICES.append("v3det")


if __name__ == "__main__":
    unified_doctor_eval.main()
