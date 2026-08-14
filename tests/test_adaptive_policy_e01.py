import unittest

from src.doctor.adaptive_policy_e01 import AdaptivePolicy, fit_statistics, topic_present


class E01PolicyTest(unittest.TestCase):
    def test_negated_risk_is_negative(self):
        self.assertFalse(topic_present("risk", "我没有自杀或自伤的想法"))

    def test_positive_risk_is_positive(self):
        self.assertTrue(topic_present("risk", "我最近有自伤的想法"))

    def test_screening_records_negative_evidence(self):
        samples = [
            {"icd_clf_label": ["F20"], "PresentIllnessHistory": "幻听"},
            {"icd_clf_label": ["F32"], "PresentIllnessHistory": "情绪低落"},
        ]
        policy = AdaptivePolicy(fit_statistics(samples), risk_override=True)
        policy.last_topic = "risk"
        policy.observe("没有自杀或者自伤想法")
        self.assertTrue(policy.risk_screened)
        self.assertFalse(policy.evidence["risk"])


if __name__ == "__main__":
    unittest.main()
