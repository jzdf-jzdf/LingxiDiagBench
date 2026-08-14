import unittest

from src.doctor.adaptive_policy_e01 import fit_statistics
from src.doctor.adaptive_policy_intake_e03 import AdaptivePolicy


class IntakeE03PolicyTest(unittest.TestCase):
    def setUp(self):
        samples = [
            {"icd_clf_label": ["F20"], "PresentIllnessHistory": "持续幻听和被害妄想"},
            {"icd_clf_label": ["F20"], "PresentIllnessHistory": "听到声音议论自己"},
            {"icd_clf_label": ["F32"], "PresentIllnessHistory": "情绪低落和兴趣减退"},
            {"icd_clf_label": ["F32"], "PresentIllnessHistory": "抑郁绝望并有自伤想法"},
        ]
        self.statistics = fit_statistics(samples)

    def test_open_intake_records_present_topics_only(self):
        policy = AdaptivePolicy(self.statistics)
        policy.observe_open_intake("最近情绪低落，而且睡不着")
        self.assertTrue(policy.evidence["depression"])
        self.assertTrue(policy.evidence["sleep"])
        self.assertNotIn("psychosis", policy.evidence)
        self.assertEqual(policy.question_count, 1)

    def test_open_intake_makes_next_selection_patient_specific(self):
        policy = AdaptivePolicy(self.statistics)
        policy.observe_open_intake("一直能听见有人议论我")
        topic, trace = policy.select()
        self.assertNotEqual(topic, "psychosis")
        self.assertIn("psychosis", trace["positive_topics_from_open_intake"])

    def test_open_intake_risk_warning_triggers_override(self):
        policy = AdaptivePolicy(self.statistics, risk_override=True)
        policy.observe_open_intake("情绪很差，觉得活着没意思")
        topic, trace = policy.select()
        self.assertEqual(topic, "risk")
        self.assertEqual(trace["reason_code"], "risk_override")

    def test_negated_open_risk_does_not_trigger_override(self):
        policy = AdaptivePolicy(self.statistics, risk_override=True)
        policy.observe_open_intake("最近心情不好，但没有自杀或自伤想法")
        _, trace = policy.select()
        self.assertFalse(trace["risk_triggered"])
        self.assertNotEqual(trace["reason_code"], "risk_override")

    def test_negative_risk_answer_closes_override(self):
        policy = AdaptivePolicy(self.statistics, risk_override=True)
        policy.observe_open_intake("我很绝望")
        topic, _ = policy.select()
        self.assertEqual(topic, "risk")
        policy.observe("没有自杀或自伤想法")
        self.assertTrue(policy.risk_screened)
        self.assertFalse(policy.evidence["risk"])


if __name__ == "__main__":
    unittest.main()
