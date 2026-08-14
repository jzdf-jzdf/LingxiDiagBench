"""E03 fair baseline: E01 information gain fitted only on paper930."""

import os
from pathlib import Path

from src.doctor.adaptive_policy_e01 import AdaptivePolicy
from src.doctor.doctor_adaptive_ig import Doctor as PrototypeDoctor


class Doctor(PrototypeDoctor):
    risk_override = False

    def __init__(self, patient_template, doctor_prompt_path, diagtree_path, model_path, use_api):
        super().__init__(patient_template, doctor_prompt_path, diagtree_path, model_path, use_api)
        default_stats = (
            Path(__file__).resolve().parents[2]
            / "experiments"
            / "adaptive_20"
            / "policy_stats_paper930.json"
        )
        stats_path = Path(os.getenv("ADAPTIVE_POLICY_STATS", str(default_stats)))
        self.policy = AdaptivePolicy.from_file(stats_path, risk_override=self.risk_override)
