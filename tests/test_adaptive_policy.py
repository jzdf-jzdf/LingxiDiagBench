import unittest

from src.doctor.adaptive_policy import AdaptivePolicy, fit_statistics


class AdaptivePolicyTest(unittest.TestCase):
    def setUp(self):
        samples = [
            {"patient_id": "1", "icd_clf_label": ["F20"], "PresentIllnessHistory": "持续幻听和被害妄想"},
            {"patient_id": "2", "icd_clf_label": ["F20"], "PresentIllnessHistory": "听到声音议论自己"},
            {"patient_id": "3", "icd_clf_label": ["F32"], "PresentIllnessHistory": "情绪低落和兴趣减退"},
            {"patient_id": "4", "icd_clf_label": ["F32"], "PresentIllnessHistory": "抑郁且绝望"},
        ]
        self.statistics = fit_statistics(samples)

    def test_probabilities_are_normalized(self):
        policy = AdaptivePolicy(self.statistics)
        self.assertAlmostEqual(sum(policy.posterior().values()), 1.0)

    def test_observation_updates_evidence(self):
        policy = AdaptivePolicy(self.statistics)
        policy.last_topic = "psychosis"
        policy.observe("我最近总能听到有人议论我")
        self.assertTrue(policy.evidence["psychosis"])

    def test_risk_override_has_priority(self):
        policy = AdaptivePolicy(self.statistics, risk_override=True)
        policy.last_topic = "depression"
        policy.observe("我很绝望，觉得活着没意思")
        topic, trace = policy.select()
        self.assertEqual(topic, "risk")
        self.assertEqual(trace["reason_code"], "risk_override")

    def test_risk_screening_blocks_repeat_override(self):
        policy = AdaptivePolicy(self.statistics, risk_override=True)
        policy.risk_triggered = True
        topic, _ = policy.select()
        self.assertEqual(topic, "risk")
        policy.observe("没有自杀或自伤想法")
        next_topic, trace = policy.select()
        self.assertNotEqual(next_topic, "risk")
        self.assertNotEqual(trace["reason_code"], "risk_override")


if __name__ == "__main__":
    unittest.main()
