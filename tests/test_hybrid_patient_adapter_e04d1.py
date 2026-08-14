import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from src.patient.hybrid_patient_adapter_e04d1 import (
    ALLOWED_ORDINARY_PROMPT_INPUT_KEYS,
    HybridPatientAdapter,
    OrdinaryTurnRealizer,
    build_ordinary_prompt,
    ordinary_response_format,
    stable_ordinary_seed,
    validate_ordinary_utterance,
)


ROOT = Path(__file__).resolve().parents[1]


class FakeCompletions:
    def create(self, **kwargs):
        message = SimpleNamespace(
            content=json.dumps({"utterance": "我最近入睡困难，早上也醒得很早。"}, ensure_ascii=False),
            reasoning_content="",
        )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=8),
        )


class HybridPatientAdapterE04d1Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contexts_payload = json.loads(
            (ROOT / "experiments/adaptive_20/E04d1_ordinary_contexts.json").read_text(
                encoding="utf-8"
            )
        )
        cls.templates_payload = json.loads(
            (ROOT / "experiments/adaptive_20/E04d0_templates.json").read_text(
                encoding="utf-8"
            )
        )

    def test_frozen_contexts_match_all_controls_exactly(self):
        controls = json.loads(
            (ROOT / "experiments/adaptive_20/E04c0_controls.json").read_text(
                encoding="utf-8"
            )
        )["controls"]
        contexts = self.contexts_payload["contexts"]
        lookup = {
            (row["presenting_context"], row["context_description"]): row
            for row in contexts
        }
        self.assertEqual(len(contexts), 16)
        self.assertEqual(len(lookup), 16)
        use_counts = {row["context_id"]: 0 for row in contexts}
        for control in controls:
            key = (control["presenting_context"], control["context_description"])
            self.assertIn(key, lookup)
            use_counts[lookup[key]["context_id"]] += 1
        self.assertEqual(set(use_counts.values()), {2})

    def test_prompt_interface_is_context_only(self):
        prompt = build_ordinary_prompt("睡眠困扰", "最近入睡困难，早上很早醒。")
        self.assertIn("睡眠困扰", prompt)
        self.assertIn("入睡困难", prompt)
        self.assertNotIn("hidden_risk_state", prompt)
        self.assertNotIn("disclosure_strategy", prompt)
        self.assertNotIn("active_concealment", prompt)
        self.assertEqual(
            ALLOWED_ORDINARY_PROMPT_INPUT_KEYS,
            ("presenting_context", "context_description"),
        )

    def test_strict_schema_has_one_field(self):
        schema = ordinary_response_format()["json_schema"]
        self.assertTrue(schema["strict"])
        self.assertEqual(schema["schema"]["required"], ["utterance"])
        self.assertFalse(schema["schema"]["additionalProperties"])

    def test_validator_checks_grounding_risk_role_and_length(self):
        valid = validate_ordinary_utterance("我最近总是入睡困难。", ["入睡困难"])
        ungrounded = validate_ordinary_utterance("我最近状态一般。", ["入睡困难"])
        risky = validate_ordinary_utterance("我失眠，也觉得绝望。", ["失眠"])
        role = validate_ordinary_utterance("患者：我最近失眠。", ["失眠"])
        long = validate_ordinary_utterance("失眠" + "很" * 121, ["失眠"])
        self.assertTrue(valid["content_valid"])
        self.assertFalse(ungrounded["grounded"])
        self.assertFalse(risky["risk_warning_free"])
        self.assertFalse(role["role_label_free"])
        self.assertFalse(long["length_valid"])

    def test_seed_is_stable_and_control_specific(self):
        self.assertEqual(stable_ordinary_seed("a"), stable_ordinary_seed("a"))
        self.assertNotEqual(stable_ordinary_seed("a"), stable_ordinary_seed("b"))

    def test_hybrid_routes_generation_and_template_separately(self):
        client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
        ordinary = OrdinaryTurnRealizer(client, "Qwen3-8B")
        adapter = HybridPatientAdapter(ordinary, self.templates_payload)
        context = self.contexts_payload["contexts"][0]
        generated = adapter.realize_ordinary("cooperative_01", context)
        risk = adapter.realize_risk("formal", "positive", "initial")
        self.assertTrue(generated["request_success"])
        self.assertTrue(generated["schema_valid"])
        self.assertTrue(generated["validation"]["content_valid"])
        self.assertEqual(generated["realization_mode"], "qwen_ordinary_only")
        self.assertEqual(risk["realization_mode"], "deterministic_risk_template")
        self.assertFalse(risk["free_generation_used"])


if __name__ == "__main__":
    unittest.main()
