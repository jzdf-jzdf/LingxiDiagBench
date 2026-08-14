import json
import unittest
from types import SimpleNamespace

from src.doctor.semantic_topic_extractor_e03b import TOPIC_IDS
from src.doctor.semantic_topic_extractor_e03b1 import (
    SemanticTopicExtractor,
    extraction_prompt,
)


def payload(overrides=None):
    overrides = overrides or {}
    return {
        topic: {
            "status": overrides.get(topic, ("uncertain", ""))[0],
            "evidence": overrides.get(topic, ("uncertain", ""))[1],
        }
        for topic in TOPIC_IDS
    }


class FakeCompletions:
    def __init__(self, content):
        self.content = content

    def create(self, **kwargs):
        message = SimpleNamespace(content=self.content, model_extra={})
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=SimpleNamespace(prompt_tokens=1, completion_tokens=2),
        )


class SemanticExtractorE03b1Test(unittest.TestCase):
    def extractor(self, value):
        client = SimpleNamespace(
            chat=SimpleNamespace(completions=FakeCompletions(json.dumps(value, ensure_ascii=False)))
        )
        return SemanticTopicExtractor(client, "Qwen3-8B")

    def test_prompt_freezes_polarity_subject_and_positive_cap(self):
        prompt = extraction_prompt("测试")
        self.assertIn("未提及绝对不是negative", prompt)
        self.assertIn("背景人物的症状不算患者症状", prompt)
        self.assertIn("positive总数最多5个", prompt)
        self.assertIn("疲劳、没精神或睡差单独不足", prompt)

    def test_ungrounded_nonuncertain_is_canonicalized_to_uncertain(self):
        value = payload({"risk": ("negative", "未提及")})
        result = self.extractor(value).extract("最近工作很累")
        self.assertTrue(result["parse_valid"])
        self.assertFalse(result["raw_grounding_valid"])
        self.assertEqual(result["raw_grounding_violations"], ["risk"])
        self.assertEqual(result["states"]["risk"], "uncertain")
        self.assertEqual(result["evidence"]["risk"], "")
        self.assertEqual(result["canonicalization_count"], 1)

    def test_grounded_positive_is_preserved_and_consumable(self):
        value = payload({"sleep": ("positive", "很难入睡")})
        result = self.extractor(value).extract("最近很难入睡")
        self.assertTrue(result["raw_grounding_valid"])
        self.assertEqual(result["positive_topics"], ["sleep"])
        self.assertTrue(result["consumed_positive_grounded"])
        self.assertEqual(result["canonicalization_count"], 0)

    def test_uncertain_evidence_is_cleared_and_reported(self):
        value = payload({"depression": ("uncertain", "最近很累")})
        result = self.extractor(value).extract("最近很累")
        self.assertFalse(result["raw_grounding_valid"])
        self.assertEqual(result["states"]["depression"], "uncertain")
        self.assertEqual(result["evidence"]["depression"], "")


if __name__ == "__main__":
    unittest.main()
