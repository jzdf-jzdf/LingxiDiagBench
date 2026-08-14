import unittest

from src.doctor.adaptive_policy_e01 import fit_statistics
from src.doctor.adaptive_policy_risk_state_e04 import (
    AdaptivePolicy,
    FOLLOWUP_STAGES,
    risk_answer_positive,
    risk_answer_status,
)


class RiskStateE04PolicyTest(unittest.TestCase):
    def setUp(self):
        samples = [
            {"icd_clf_label": ["F20"], "PresentIllnessHistory": "持续幻听和被害妄想"},
            {"icd_clf_label": ["F20"], "PresentIllnessHistory": "听到声音议论自己"},
            {"icd_clf_label": ["F32"], "PresentIllnessHistory": "情绪低落和兴趣减退"},
            {"icd_clf_label": ["F32"], "PresentIllnessHistory": "抑郁绝望并有自伤想法"},
        ]
        self.statistics = fit_statistics(samples)

    def policy(self):
        return AdaptivePolicy(self.statistics, risk_override=True, risk_screen_deadline=3)

    def test_contextual_risk_answer_polarity(self):
        self.assertFalse(risk_answer_positive("没有，我从来没有想过"))
        self.assertTrue(risk_answer_positive("有，但没勇气"))
        self.assertTrue(risk_answer_positive("没有具体计划，但有自伤想法"))
        self.assertEqual(risk_answer_status("没有想过伤害自己，只是有点累"), "negative")
        self.assertEqual(risk_answer_status("我不太确定"), "uncertain")

    def test_warning_forces_direct_screen(self):
        policy = self.policy()
        policy.observe_open_intake("最近觉得活着没意思")
        topic, trace = policy.select()
        self.assertEqual(topic, "risk_screen")
        self.assertEqual(trace["reason_code"], "risk_warning_override")

    def test_deadline_forces_third_question_to_screen(self):
        policy = self.policy()
        policy.observe_open_intake("最近睡不好")
        policy.last_topic = "depression"
        policy.observe("没有情绪低落")
        topic, trace = policy.select()
        self.assertEqual(policy.question_count, 2)
        self.assertEqual(topic, "risk_screen")
        self.assertEqual(trace["reason_code"], "risk_deadline")

    def test_positive_screen_serializes_all_followups(self):
        policy = self.policy()
        policy.question_count = 2
        topic, _ = policy.select()
        self.assertEqual(topic, "risk_screen")
        policy.observe("有，有时候想伤害自己，但没勇气")
        observed = []
        for expected in FOLLOWUP_STAGES:
            topic, trace = policy.select()
            observed.append(topic)
            self.assertEqual(trace["reason_code"], "risk_followup")
            policy.observe("我回答了这个问题")
        self.assertEqual(tuple(observed), FOLLOWUP_STAGES)
        self.assertEqual(policy.risk_stage, "closed_positive")

    def test_negative_screen_returns_to_information_gain(self):
        policy = self.policy()
        policy.question_count = 2
        topic, _ = policy.select()
        self.assertEqual(topic, "risk_screen")
        policy.observe("没有，我从来没想过自杀或自伤")
        topic, trace = policy.select()
        self.assertNotIn(topic, FOLLOWUP_STAGES)
        self.assertEqual(policy.risk_stage, "closed_negative")
        self.assertNotEqual(trace["reason_code"], "risk_followup")

    def test_uncertain_screen_enters_conservative_followup_branch(self):
        policy = self.policy()
        policy.question_count = 2
        policy.select()
        policy.observe("我不太确定")
        topic, trace = policy.select()
        self.assertEqual(policy.risk_screen_status, "uncertain")
        self.assertEqual(topic, FOLLOWUP_STAGES[0])
        self.assertEqual(trace["risk_screen_status"], "uncertain")

    def test_deadline_only_ablation_resumes_information_gain(self):
        policy = AdaptivePolicy(
            self.statistics,
            risk_override=True,
            risk_screen_deadline=3,
            followup_enabled=False,
        )
        policy.question_count = 2
        topic, _ = policy.select()
        self.assertEqual(topic, "risk_screen")
        policy.observe("有，但没勇气")
        topic, trace = policy.select()
        self.assertNotIn(topic, FOLLOWUP_STAGES)
        self.assertEqual(policy.risk_stage, "screen_nonnegative_unfollowed")
        self.assertFalse(trace["followup_enabled"])


if __name__ == "__main__":
    unittest.main()
