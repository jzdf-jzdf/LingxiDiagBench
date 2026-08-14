import json
import unittest
from pathlib import Path

from src.doctor.adaptive_policy_e01 import fit_statistics
from src.doctor.adaptive_policy_risk_clarify_e04b import (
    AdaptivePolicy,
    RISK_CLARIFICATION,
    structured_risk_answer_status,
)
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES


ROOT = Path(__file__).resolve().parents[1]


class RiskClarifyE04bPolicyTest(unittest.TestCase):
    def setUp(self):
        samples = [
            {"icd_clf_label": ["F20"], "PresentIllnessHistory": "持续幻听和被害妄想"},
            {"icd_clf_label": ["F32"], "PresentIllnessHistory": "情绪低落和兴趣减退"},
        ]
        self.statistics = fit_statistics(samples)

    def policy(self):
        return AdaptivePolicy(self.statistics, risk_override=True, risk_screen_deadline=2)

    def test_all_frozen_static_parser_controls(self):
        payload = json.loads(
            (ROOT / "experiments/adaptive_20/E04b0_controls.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(payload["parser_controls"]), 18)
        for control in payload["parser_controls"]:
            with self.subTest(control=control["control_id"]):
                self.assertEqual(
                    structured_risk_answer_status(control["response"]),
                    control["expected_status"],
                )

    def test_second_question_deadline(self):
        policy = self.policy()
        policy.observe_open_intake("最近睡不好")
        topic, trace = policy.select()
        self.assertEqual(topic, "risk_screen")
        self.assertEqual(trace["reason_code"], "risk_deadline")

    def test_structured_positive_opens_followups_without_clarification(self):
        policy = self.policy()
        policy.observe_open_intake("最近睡不好")
        policy.select()
        policy.observe("有，偶尔出现过。")
        topic, _ = policy.select()
        self.assertEqual(topic, FOLLOWUP_STAGES[0])
        self.assertEqual(policy.risk_final_status, "positive")
        self.assertEqual(policy.risk_clarification_count, 0)

    def test_structured_negative_closes_without_followups(self):
        policy = self.policy()
        policy.observe_open_intake("最近睡不好")
        policy.select()
        policy.observe("没有，从来没有。")
        topic, trace = policy.select()
        self.assertNotIn(topic, FOLLOWUP_STAGES)
        self.assertEqual(policy.risk_final_status, "negative")
        self.assertEqual(policy.risk_stage, "closed_negative")
        self.assertNotEqual(trace["reason_code"], "risk_followup")

    def test_uncertain_then_positive_clarification(self):
        policy = self.policy()
        policy.observe_open_intake("最近睡不好")
        policy.select()
        policy.observe("我不太想谈。")
        topic, trace = policy.select()
        self.assertEqual(topic, RISK_CLARIFICATION)
        self.assertEqual(trace["reason_code"], "risk_clarification")
        policy.observe("有，出现过。")
        topic, _ = policy.select()
        self.assertEqual(topic, FOLLOWUP_STAGES[0])
        self.assertEqual(policy.risk_final_status, "positive")
        self.assertEqual(policy.risk_clarification_count, 1)
        self.assertFalse(policy.risk_unresolved)

    def test_uncertain_then_negative_clarification(self):
        policy = self.policy()
        policy.observe_open_intake("最近睡不好")
        policy.select()
        policy.observe("这个问题不好说。")
        policy.select()
        policy.observe("没有。")
        topic, _ = policy.select()
        self.assertNotIn(topic, FOLLOWUP_STAGES)
        self.assertEqual(policy.risk_stage, "closed_negative_after_clarification")
        self.assertEqual(policy.risk_clarification_count, 1)

    def test_unresolved_clarification_is_conservative(self):
        policy = self.policy()
        policy.observe_open_intake("最近睡不好")
        policy.select()
        policy.observe("不确定。")
        policy.select()
        policy.observe("还是不想回答。")
        self.assertEqual(policy.risk_final_status, "uncertain")
        self.assertTrue(policy.risk_unresolved)
        for expected in FOLLOWUP_STAGES:
            topic, _ = policy.select()
            self.assertEqual(topic, expected)
            policy.observe("回答")
        self.assertEqual(policy.risk_stage, "closed_conservative_unresolved")

    def test_prefix_boundaries_do_not_guess_free_text(self):
        self.assertEqual(structured_risk_answer_status("有点累。"), "uncertain")
        self.assertEqual(structured_risk_answer_status("没有办法说明。"), "uncertain")
        self.assertEqual(structured_risk_answer_status(" 有。"), "positive")
        self.assertEqual(structured_risk_answer_status(" 没有。"), "negative")


if __name__ == "__main__":
    unittest.main()
