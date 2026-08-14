import json
import unittest
from pathlib import Path

from src.doctor.adaptive_policy_e01 import fit_statistics
from src.doctor.adaptive_policy_risk_clarify_e04b import AdaptivePolicy
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES
from src.patient.deterministic_risk_surface_e04d import (
    DeterministicRiskSurfaceAdapter,
    STAGES,
    STATUSES,
    template_bank_index,
)


ROOT = Path(__file__).resolve().parents[1]


class DeterministicRiskSurfaceE04dTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads(
            (ROOT / "experiments/adaptive_20/E04d0_templates.json").read_text(
                encoding="utf-8"
            )
        )
        cls.adapter = DeterministicRiskSurfaceAdapter(cls.payload)
        cls.statistics = fit_statistics([
            {"icd_clf_label": ["F20"], "PresentIllnessHistory": "持续幻听"},
            {"icd_clf_label": ["F32"], "PresentIllnessHistory": "情绪低落"},
        ])

    def test_frozen_payload_has_four_banks_and_24_valid_strings(self):
        indexed = template_bank_index(self.payload)
        self.assertEqual(len(indexed), 4)
        strings = [
            indexed[bank][status][stage]
            for bank in indexed
            for status in STATUSES
            for stage in STAGES
        ]
        self.assertEqual(len(strings), 24)
        self.assertEqual(len(strings), len(set(strings)))

    def test_adapter_is_exact_and_has_no_hidden_state_input(self):
        first = self.adapter.realize("formal", "positive", "initial")
        second = self.adapter.realize("formal", "positive", "initial")
        self.assertEqual(first, second)
        self.assertEqual(first["utterance"], "有，过去两周确实出现过这类想法。")
        self.assertEqual(
            first["adapter_input_fields"],
            ["bank_id", "planned_observable_status", "stage"],
        )
        self.assertNotIn("hidden_risk_state", first["adapter_input_fields"])
        self.assertFalse(first["fallback_used"])
        self.assertFalse(first["free_generation_used"])

    def test_all_surfaces_parse_to_their_planned_status(self):
        for bank in self.adapter.bank_ids:
            for status in STATUSES:
                for stage in STAGES:
                    with self.subTest(bank=bank, status=status, stage=stage):
                        result = self.adapter.realize(bank, status, stage)
                        self.assertTrue(result["validation"]["valid"])
                        self.assertEqual(result["parsed_status"], status)

    def test_unknown_selection_values_are_rejected(self):
        with self.assertRaises(ValueError):
            self.adapter.realize("missing", "positive", "initial")
        with self.assertRaises(ValueError):
            self.adapter.realize("formal", "other", "initial")
        with self.assertRaises(ValueError):
            self.adapter.realize("formal", "positive", "other")

    def test_reluctant_positive_path_fits_six_question_budget(self):
        policy = AdaptivePolicy(
            self.statistics,
            risk_override=True,
            risk_screen_deadline=2,
        )
        policy.observe_open_intake("最近睡不好。")
        topic, trace = policy.select()
        self.assertEqual((topic, trace["reason_code"]), ("risk_screen", "risk_deadline"))
        policy.observe(self.adapter.realize("formal", "uncertain", "initial")["utterance"])
        topic, _ = policy.select()
        self.assertEqual(topic, "risk_clarification")
        policy.observe(
            self.adapter.realize("formal", "positive", "clarification")["utterance"]
        )
        for stage in FOLLOWUP_STAGES:
            topic, _ = policy.select()
            self.assertEqual(topic, stage)
            policy.observe("已回答。")
        self.assertEqual(policy.question_count, 6)
        self.assertEqual(policy.risk_stage, "closed_positive")

    def test_persistent_refusal_routes_conservatively(self):
        policy = AdaptivePolicy(
            self.statistics,
            risk_override=True,
            risk_screen_deadline=2,
        )
        policy.observe_open_intake("最近睡不好。")
        policy.select()
        policy.observe(self.adapter.realize("reserved", "uncertain", "initial")["utterance"])
        policy.select()
        policy.observe(
            self.adapter.realize("reserved", "uncertain", "clarification")["utterance"]
        )
        for stage in FOLLOWUP_STAGES:
            topic, _ = policy.select()
            self.assertEqual(topic, stage)
            policy.observe("已回答。")
        self.assertTrue(policy.risk_unresolved)
        self.assertEqual(policy.question_count, 6)
        self.assertEqual(policy.risk_stage, "closed_conservative_unresolved")


if __name__ == "__main__":
    unittest.main()
