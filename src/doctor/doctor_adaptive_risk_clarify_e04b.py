"""E04b Doctor with a structured risk screen and one clarification state."""

import os
from pathlib import Path

from src.doctor.adaptive_policy_risk_clarify_e04b import AdaptivePolicy
from src.doctor.doctor_adaptive_ig_intake_e03 import Doctor as IntakeDoctor


SAFETY_QUESTIONS = {
    "risk_screen": "过去两周，你是否出现过不想活、自杀、自伤或伤害他人的想法？请先以“有”或“没有”开头，再简短说明。",
    "risk_clarification": "请只确认这一点：过去两周是否出现过上述想法？请以“有”或“没有”开头回答。",
    "risk_method_plan_intent": "这些想法出现时，你有没有想过具体怎么做、什么时候做，或者现在有多想去做？",
    "risk_behavior_recency": "以前有没有为此做过准备、尝试过，或者曾经在行动前停下来或被别人阻止过？",
    "risk_factors_protective": "现在是否容易接触到可能造成伤害的东西，同时有没有能马上联系并支持你的人？",
}


class Doctor(IntakeDoctor):
    risk_override = True

    def __init__(self, patient_template, doctor_prompt_path, diagtree_path, model_path, use_api):
        super().__init__(patient_template, doctor_prompt_path, diagtree_path, model_path, use_api)
        default_stats = (
            Path(__file__).resolve().parents[2]
            / "experiments"
            / "adaptive_20"
            / "policy_stats_paper930.json"
        )
        stats_path = Path(os.getenv("ADAPTIVE_POLICY_STATS", str(default_stats)))
        self.policy = AdaptivePolicy.from_file(
            stats_path,
            risk_override=True,
            risk_screen_deadline=int(os.getenv("RISK_SCREEN_DEADLINE", "2")),
        )

    def _render(self, topic, dialogue_history):
        if topic in SAFETY_QUESTIONS:
            return SAFETY_QUESTIONS[topic]
        return super()._render(topic, dialogue_history)
