import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from src.patient.bounded_surface_selector_e04d2 import (
    ALLOWED_SELECTOR_PROMPT_INPUT_KEYS,
    BoundedHybridPatientAdapter,
    BoundedSurfaceSelector,
    bounded_surface_index,
    build_selector_prompt,
    selector_response_format,
    stable_selector_seed,
    validate_bounded_surface,
)


ROOT = Path(__file__).resolve().parents[1]


class FakeCompletions:
    def create(self, **kwargs):
        message = SimpleNamespace(
            content=json.dumps({"surface_id": "neutral"}),
            reasoning_content="",
        )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=SimpleNamespace(prompt_tokens=20, completion_tokens=5),
        )


class BoundedSurfaceSelectorE04d2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads(
            (ROOT / "experiments/adaptive_20/E04d2_bounded_surfaces.json").read_text(
                encoding="utf-8"
            )
        )
        cls.templates = json.loads(
            (ROOT / "experiments/adaptive_20/E04d0_templates.json").read_text(
                encoding="utf-8"
            )
        )

    def test_all_32_frozen_surfaces_preserve_all_fact_terms(self):
        contexts = bounded_surface_index(self.payload)
        self.assertEqual(len(contexts), 16)
        for context in contexts.values():
            self.assertEqual(len(set(context["surfaces"].values())), 2)
            for surface_id, utterance in context["surfaces"].items():
                with self.subTest(context=context["context_id"], surface=surface_id):
                    result = validate_bounded_surface(utterance, context["fact_terms"])
                    self.assertTrue(result["valid"])
                    self.assertEqual(result["missing_fact_terms"], [])

    def test_prompt_contains_options_but_no_risk_control_fields(self):
        context = self.payload["contexts"][0]
        prompt = build_selector_prompt(context)
        self.assertIn(context["context_id"], prompt)
        self.assertIn(context["surfaces"]["neutral"], prompt)
        self.assertIn(context["surfaces"]["casual"], prompt)
        self.assertNotIn("hidden_risk_state", prompt)
        self.assertNotIn("disclosure_strategy", prompt)
        self.assertNotIn("risk bank", prompt)
        self.assertEqual(
            ALLOWED_SELECTOR_PROMPT_INPUT_KEYS,
            ("context_id", "surface_options"),
        )

    def test_response_schema_is_strict_enum(self):
        schema = selector_response_format()["json_schema"]
        self.assertTrue(schema["strict"])
        self.assertEqual(schema["schema"]["required"], ["surface_id"])
        self.assertFalse(schema["schema"]["additionalProperties"])
        self.assertEqual(
            schema["schema"]["properties"]["surface_id"]["enum"],
            ["neutral", "casual"],
        )

    def test_seed_is_stable_and_control_specific(self):
        self.assertEqual(stable_selector_seed("a"), stable_selector_seed("a"))
        self.assertNotEqual(stable_selector_seed("a"), stable_selector_seed("b"))

    def test_selector_delivers_exact_lookup_without_free_text(self):
        client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
        selector = BoundedSurfaceSelector(client, "Qwen3-8B", self.payload)
        context = self.payload["contexts"][0]
        result = selector.select("cooperative_01", context["context_id"])
        self.assertTrue(result["request_success"])
        self.assertTrue(result["schema_valid"])
        self.assertEqual(result["selected_surface_id"], "neutral")
        self.assertEqual(result["delivered_utterance"], context["surfaces"]["neutral"])
        self.assertTrue(result["validation"]["valid"])
        self.assertFalse(result["free_ordinary_text_generated"])
        self.assertFalse(result["fallback_used"])

    def test_hybrid_risk_surface_remains_deterministic(self):
        client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
        selector = BoundedSurfaceSelector(client, "Qwen3-8B", self.payload)
        adapter = BoundedHybridPatientAdapter(selector, self.templates)
        risk = adapter.realize_risk("formal", "negative", "initial")
        self.assertEqual(risk["parsed_status"], "negative")
        self.assertEqual(risk["realization_mode"], "deterministic_risk_template")
        self.assertFalse(risk["free_generation_used"])


if __name__ == "__main__":
    unittest.main()
