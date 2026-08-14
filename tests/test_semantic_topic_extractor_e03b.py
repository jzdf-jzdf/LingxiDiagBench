import json
import unittest
from types import SimpleNamespace

from src.doctor.adaptive_policy_e01 import fit_statistics
from src.doctor.adaptive_policy_semantic_e03b import AdaptivePolicy
from src.doctor.semantic_topic_extractor_e03b import (
    SemanticTopicExtractor,
    TOPIC_IDS,
    response_format,
)


def extraction_payload(overrides=None):
    overrides = overrides or {}
    payload = {}
    for topic in TOPIC_IDS:
        status, evidence = overrides.get(topic, ("uncertain", ""))
        payload[topic] = {"status": status, "evidence": evidence}
    return payload


class FakeCompletions:
    def __init__(self, content):
        self.content = content
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        message = SimpleNamespace(content=self.content, model_extra={})
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=20),
        )


class SemanticExtractorE03bTest(unittest.TestCase):
    def test_response_format_is_strict_json_schema(self):
        value = response_format()
        self.assertEqual(value["type"], "json_schema")
        self.assertTrue(value["json_schema"]["strict"])
        self.assertEqual(set(value["json_schema"]["schema"]["properties"]), set(TOPIC_IDS))

    def test_extract_returns_grounded_states_and_fixed_request(self):
        payload = extraction_payload({
            "psychosis": ("positive", "听到有人说话"),
            "risk": ("negative", "没有自杀想法"),
        })
        fake = FakeCompletions(json.dumps(payload, ensure_ascii=False))
        client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
        extractor = SemanticTopicExtractor(client, "Qwen3-8B", seed=100)
        result = extractor.extract("我听到有人说话，但没有自杀想法")
        self.assertTrue(result["parse_valid"])
        self.assertTrue(result["evidence_grounded"])
        self.assertEqual(result["positive_topics"], ["psychosis"])
        self.assertEqual(result["negative_topics"], ["risk"])
        self.assertEqual(fake.kwargs["temperature"], 0.0)
        self.assertEqual(fake.kwargs["response_format"]["type"], "json_schema")
        self.assertIsInstance(fake.kwargs["seed"], int)

    def test_ungrounded_evidence_is_rejected(self):
        payload = extraction_payload({"sleep": ("positive", "并未出现的证据")})
        fake = FakeCompletions(json.dumps(payload, ensure_ascii=False))
        client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
        result = SemanticTopicExtractor(client, "Qwen3-8B").extract("最近睡不好")
        self.assertTrue(result["parse_valid"])
        self.assertFalse(result["evidence_grounded"])
        self.assertEqual(result["ungrounded_topics"], ["sleep"])

    def test_malformed_json_is_parse_failure(self):
        fake = FakeCompletions("not-json")
        client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
        result = SemanticTopicExtractor(client, "Qwen3-8B").extract("最近睡不好")
        self.assertFalse(result["parse_valid"])
        self.assertIn("JSONDecodeError", result["error"])

    def test_policy_uses_only_semantic_positives(self):
        samples = [
            {"icd_clf_label": ["F20"], "PresentIllnessHistory": "幻听"},
            {"icd_clf_label": ["F32"], "PresentIllnessHistory": "情绪低落"},
        ]
        policy = AdaptivePolicy(fit_statistics(samples))
        policy.observe_open_intake_semantic("最近听到声音，但不焦虑", {
            "parse_valid": True,
            "evidence_grounded": True,
            "positive_topics": ["psychosis"],
            "negative_topics": ["anxiety"],
            "evidence": {"psychosis": "听到声音", "anxiety": "不焦虑"},
        })
        self.assertTrue(policy.evidence["psychosis"])
        self.assertNotIn("anxiety", policy.evidence)
        self.assertIn("psychosis", policy.asked_topics)
        self.assertEqual(policy.question_count, 1)

    def test_policy_falls_back_to_lexical_on_invalid_extraction(self):
        samples = [
            {"icd_clf_label": ["F20"], "PresentIllnessHistory": "幻听"},
            {"icd_clf_label": ["F32"], "PresentIllnessHistory": "情绪低落"},
        ]
        policy = AdaptivePolicy(fit_statistics(samples))
        policy.observe_open_intake_semantic("最近一直幻听", {
            "parse_valid": False,
            "evidence_grounded": False,
        })
        self.assertTrue(policy.extractor_fallback)
        self.assertTrue(policy.evidence["psychosis"])


if __name__ == "__main__":
    unittest.main()
