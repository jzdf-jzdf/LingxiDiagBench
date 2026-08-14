"""Candidate E03 Doctor: one open intake question before E01 information gain."""

import json
import os
from pathlib import Path

from src.doctor.adaptive_policy_intake_e03 import AdaptivePolicy
from src.doctor.doctor_adaptive_ig import Doctor as BaseDoctor


class Doctor(BaseDoctor):
    risk_override = False

    def __init__(self, patient_template, doctor_prompt_path, diagtree_path, model_path, use_api):
        super().__init__(patient_template, doctor_prompt_path, diagtree_path, model_path, use_api)
        default_stats = Path(__file__).resolve().parents[2] / "experiments" / "adaptive_20" / "policy_stats_paper930.json"
        stats_path = Path(os.getenv("ADAPTIVE_POLICY_STATS", str(default_stats)))
        self.policy = AdaptivePolicy.from_file(stats_path, risk_override=self.risk_override)
        self.awaiting_open_intake = True

    def doctor_response_gen(self, patient_response, dialogue_history):
        if self.turn_index == 0 and not dialogue_history:
            self.turn_index += 1
            trace = {
                "reason_code": "open_intake",
                "selected_topic": "presenting_problem",
                "questions_observed": 0,
            }
            reasoning = json.dumps(trace, ensure_ascii=False, sort_keys=True)
            print(f"[Adaptive] {reasoning}")
            return "你好，最近最让你困扰的情况是什么？", "presenting_problem", reasoning

        if patient_response:
            if self.awaiting_open_intake:
                self.policy.observe_open_intake(patient_response)
                self.awaiting_open_intake = False
            else:
                self.policy.observe(patient_response)
        topic, trace = self.policy.select()
        if topic is None:
            reasoning = json.dumps(trace, ensure_ascii=False, sort_keys=True)
            return "诊断结束，已完成本次信息采集。", None, reasoning
        question = self._render(topic, dialogue_history)
        self.turn_index += 1
        reasoning = json.dumps(trace, ensure_ascii=False, sort_keys=True)
        print(f"[Adaptive] {reasoning}")
        return question, topic, reasoning
