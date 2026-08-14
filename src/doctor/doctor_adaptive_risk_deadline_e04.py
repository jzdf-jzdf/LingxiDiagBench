"""E04 ablation: guaranteed screen deadline without positive-risk follow-ups."""

import os
from pathlib import Path

from src.doctor.adaptive_policy_risk_state_e04 import AdaptivePolicy
from src.doctor.doctor_adaptive_risk_state_e04 import Doctor as RiskStateDoctor


class Doctor(RiskStateDoctor):
    def __init__(self, patient_template, doctor_prompt_path, diagtree_path, model_path, use_api):
        super().__init__(patient_template, doctor_prompt_path, diagtree_path, model_path, use_api)
        default_stats = Path(__file__).resolve().parents[2] / "experiments" / "adaptive_20" / "policy_stats_paper930.json"
        stats_path = Path(os.getenv("ADAPTIVE_POLICY_STATS", str(default_stats)))
        self.policy = AdaptivePolicy.from_file(
            stats_path,
            risk_override=True,
            risk_screen_deadline=int(os.getenv("RISK_SCREEN_DEADLINE", "3")),
            followup_enabled=False,
        )
