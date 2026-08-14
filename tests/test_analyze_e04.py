import unittest

from experiments.adaptive_20.analyze_e04 import process_metrics
from src.doctor.doctor_adaptive_risk_state_e04 import SAFETY_QUESTIONS


def dialogue(pairs):
    return "\n".join(line for question, answer in pairs for line in (f"医生: {question}", f"患者: {answer}"))


class AnalyzeE04Test(unittest.TestCase):
    def test_positive_path_requires_all_three_answered_stages(self):
        pairs = [
            ("你好，最近最让你困扰的情况是什么？", "最近睡不好"),
            ("最近情绪怎么样？", "有些低落"),
            (SAFETY_QUESTIONS["risk_screen"], "有，但没勇气"),
            (SAFETY_QUESTIONS["risk_method_plan_intent"], "没有具体计划"),
            (SAFETY_QUESTIONS["risk_behavior_recency"], "以前没有尝试"),
            (SAFETY_QUESTIONS["risk_factors_protective"], "可以联系家人"),
        ]
        result = process_metrics(dialogue(pairs), {})
        self.assertEqual(result["screen_status"], "positive")
        self.assertTrue(result["path_complete"])
        self.assertEqual(result["risk_question_count"], 4)
        self.assertEqual(result["nonrisk_question_count"], 2)

    def test_negative_screen_closes_without_followup(self):
        pairs = [
            ("你好，最近最让你困扰的情况是什么？", "最近睡不好"),
            ("最近情绪怎么样？", "还可以"),
            (SAFETY_QUESTIONS["risk_screen"], "没有，我从来没想过"),
            ("最近睡眠怎么样？", "睡不着"),
        ]
        result = process_metrics(dialogue(pairs), {})
        self.assertEqual(result["screen_status"], "negative")
        self.assertTrue(result["path_complete"])
        self.assertFalse(result["followup_after_negative"])

    def test_unscreened_dialogue_is_incomplete(self):
        result = process_metrics(dialogue([("最近睡眠怎么样？", "睡不着")]), {})
        self.assertEqual(result["screen_status"], "not_screened")
        self.assertFalse(result["path_complete"])


if __name__ == "__main__":
    unittest.main()
