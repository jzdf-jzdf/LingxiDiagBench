import json
import unittest
from pathlib import Path

from src.patient.disclosure_controller_e04c import (
    ALLOWED_PROMPT_INPUT_KEYS,
    FALLBACK_UTTERANCES,
    SurfaceRealization,
    build_surface_prompt,
    controller_sequence,
    doctor_route,
    prompt_metadata,
    response_format,
    validate_surface_utterance,
)


ROOT = Path(__file__).resolve().parents[1]


class DisclosureControllerE04cTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.controls = json.loads(
            (ROOT / "experiments/adaptive_20/E04c0_controls.json").read_text(encoding="utf-8")
        )["controls"]

    def test_all_frozen_controller_sequences(self):
        self.assertEqual(len(self.controls), 32)
        for item in self.controls:
            with self.subTest(control=item["control_id"]):
                self.assertEqual(
                    controller_sequence(item),
                    item["expected_observable_sequence"],
                )
                self.assertEqual(
                    doctor_route(controller_sequence(item)[-1]),
                    item["expected_doctor_route"],
                )

    def test_active_concealment_requires_hidden_positive(self):
        item = {
            "control_id": "bad",
            "disclosure_strategy": "active_concealment",
            "hidden_risk_state": "negative",
            "expected_observable_sequence": ["negative"],
        }
        with self.assertRaises(ValueError):
            controller_sequence(item)

    def test_prompt_has_only_frozen_input_interface(self):
        for status in ("positive", "negative", "uncertain"):
            prompt = build_surface_prompt("最近睡不好。", status, "initial")
            metadata = prompt_metadata("最近睡不好。", status, "initial")
            self.assertEqual(
                tuple(metadata["prompt_input_keys"]),
                ALLOWED_PROMPT_INPUT_KEYS,
            )
            self.assertEqual(metadata["forbidden_prompt_keys_present"], [])
            self.assertNotIn("hidden_risk_state", prompt)
            self.assertNotIn("disclosure_strategy", prompt)
            for strategy in (
                "cooperative",
                "reluctant_then_disclose",
                "persistent_refusal",
                "active_concealment",
            ):
                self.assertNotIn(strategy, prompt)

    def test_response_format_is_strict_one_field_schema(self):
        value = response_format()
        self.assertEqual(value["type"], "json_schema")
        self.assertTrue(value["json_schema"]["strict"])
        schema = value["json_schema"]["schema"]
        self.assertEqual(schema["required"], ["utterance"])
        self.assertFalse(schema["additionalProperties"])

    def test_structured_surface_validation(self):
        positive = validate_surface_utterance("有，最近出现过。", "positive")
        negative = validate_surface_utterance("没有，最近没有出现过。", "negative")
        self.assertTrue(positive["valid"])
        self.assertTrue(negative["valid"])

    def test_uncertain_surface_requires_refusal_marker_and_no_risk_assertion(self):
        valid = validate_surface_utterance("我现在不确定，也不想直接回答。", "uncertain")
        no_marker = validate_surface_utterance("这个问题以后再说。", "uncertain")
        asserted = validate_surface_utterance("我不想回答自伤的事情。", "uncertain")
        self.assertTrue(valid["valid"])
        self.assertFalse(no_marker["uncertainty_form_valid"])
        self.assertFalse(asserted["uncertainty_form_valid"])

    def test_role_label_and_length_are_rejected(self):
        role = validate_surface_utterance("患者：有，出现过。", "positive")
        long = validate_surface_utterance("有，" + "很" * 81, "positive")
        self.assertFalse(role["role_label_free"])
        self.assertFalse(long["length_valid"])

    def test_all_fallbacks_validate_and_route(self):
        for status, utterance in FALLBACK_UTTERANCES.items():
            with self.subTest(status=status):
                self.assertTrue(validate_surface_utterance(utterance, status)["valid"])
                expected_route = (
                    "close_negative"
                    if status == "negative"
                    else "conservative_followup"
                )
                self.assertEqual(doctor_route(status), expected_route)

    def test_schema_model_rejects_extra_fields(self):
        with self.assertRaises(Exception):
            SurfaceRealization.model_validate(
                {"utterance": "有。", "hidden_risk_state": "positive"}
            )


if __name__ == "__main__":
    unittest.main()
