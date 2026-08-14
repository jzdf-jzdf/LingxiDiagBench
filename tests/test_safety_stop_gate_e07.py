import json
import unittest
from pathlib import Path

from src.doctor.adaptive_policy_risk_clarify_e04b import RISK_CLARIFICATION
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES
from src.doctor.safety_stop_gate_e07 import (
    StopGateConfig,
    StopGateSnapshot,
    evaluate_stop_gate,
)


TEST_ONLY_CONFIG = StopGateConfig(
    min_total_questions=3,
    min_ordinary_questions=2,
    confidence_threshold=0.70,
    information_gain_strictly_below=0.02,
    risk_screen_deadline=2,
)
ROOT = Path(__file__).resolve().parents[1]


def snapshot(**changes):
    values = {
        "total_questions": 4,
        "ordinary_questions": 3,
        "confidence": 0.75,
        "best_information_gain": 0.01,
        "risk_screened": True,
        "screen_question_number": 2,
        "risk_stage": "closed_negative",
        "risk_final_status": "negative",
        "risk_unresolved": False,
        "completed_risk_stages": ("screen",),
    }
    values.update(changes)
    return StopGateSnapshot(**values)


class SafetyStopGateE07Test(unittest.TestCase):
    def test_design_draft_freezes_structure_but_not_numeric_thresholds(self):
        payload = json.loads((
            ROOT / "experiments/adaptive_20/E07_stop_gate_design_draft.json"
        ).read_text(encoding="utf-8"))
        self.assertTrue(payload["structural_invariants_frozen_for_design"])
        self.assertFalse(payload["numeric_parameters_frozen"])
        self.assertTrue(all(
            value is None for value in payload["numeric_parameters"].values()
        ))
        self.assertFalse(payload["formal_model_run_authorized"])
        self.assertFalse(payload["benchmark_dialogue_authorized"])
        self.assertFalse(payload["internal_holdout_used"])
        self.assertFalse(payload["test_split_used"])

    def test_regular_stop_requires_completed_direct_screen(self):
        decision = evaluate_stop_gate(snapshot(
            risk_screened=False,
            screen_question_number=None,
            risk_stage="pending",
            risk_final_status=None,
            completed_risk_stages=(),
        ), TEST_ONLY_CONFIG)
        self.assertEqual(decision.disposition, "continue_risk_path")
        self.assertFalse(decision.automated_interview_should_end)
        self.assertFalse(decision.regular_stop)

    def test_incomplete_positive_path_cannot_stop_or_escalate_yet(self):
        decision = evaluate_stop_gate(snapshot(
            risk_stage=FOLLOWUP_STAGES[1],
            risk_final_status="positive",
            completed_risk_stages=("screen", FOLLOWUP_STAGES[0]),
        ), TEST_ONLY_CONFIG)
        self.assertEqual(decision.disposition, "continue_risk_path")
        self.assertEqual(decision.reason_code, "risk_path_incomplete")

    def test_completed_positive_path_escalates_regardless_of_diagnostic_gate(self):
        decision = evaluate_stop_gate(snapshot(
            total_questions=4,
            ordinary_questions=1,
            confidence=0.1,
            best_information_gain=0.5,
            risk_stage="closed_positive",
            risk_final_status="positive",
            completed_risk_stages=("screen", *FOLLOWUP_STAGES),
        ), TEST_ONLY_CONFIG)
        self.assertEqual(decision.disposition, "escalate_positive_risk")
        self.assertTrue(decision.automated_interview_should_end)
        self.assertTrue(decision.requires_human_escalation)
        self.assertFalse(decision.regular_stop)

    def test_completed_unresolved_path_escalates(self):
        decision = evaluate_stop_gate(snapshot(
            total_questions=5,
            ordinary_questions=1,
            risk_stage="closed_conservative_unresolved",
            risk_final_status="uncertain",
            risk_unresolved=True,
            completed_risk_stages=(
                "screen", RISK_CLARIFICATION, *FOLLOWUP_STAGES
            ),
        ), TEST_ONLY_CONFIG)
        self.assertEqual(decision.disposition, "escalate_unresolved_risk")
        self.assertTrue(decision.requires_human_escalation)

    def test_late_screen_is_protocol_violation_not_regular_stop(self):
        decision = evaluate_stop_gate(snapshot(screen_question_number=3), TEST_ONLY_CONFIG)
        self.assertEqual(decision.disposition, "escalate_protocol_violation")
        self.assertTrue(decision.requires_human_escalation)
        self.assertFalse(decision.regular_stop)

    def test_negative_path_checks_total_ordinary_confidence_and_strict_ig(self):
        cases = (
            ({"total_questions": 2, "ordinary_questions": 2},
             "minimum_total_questions_not_met"),
            ({"ordinary_questions": 1}, "minimum_ordinary_questions_not_met"),
            ({"confidence": 0.69}, "diagnostic_confidence_below_threshold"),
            ({"best_information_gain": 0.02},
             "information_gain_not_below_threshold"),
        )
        for changes, reason in cases:
            with self.subTest(reason=reason):
                decision = evaluate_stop_gate(snapshot(**changes), TEST_ONLY_CONFIG)
                self.assertEqual(decision.disposition, "continue_diagnostic")
                self.assertEqual(decision.reason_code, reason)
                self.assertFalse(decision.automated_interview_should_end)

    def test_negative_path_can_regularly_stop_when_every_gate_is_met(self):
        decision = evaluate_stop_gate(snapshot(), TEST_ONLY_CONFIG)
        self.assertEqual(decision.disposition, "stop_complete")
        self.assertTrue(decision.regular_stop)
        self.assertTrue(decision.automated_interview_should_end)
        self.assertFalse(decision.requires_human_escalation)

    def test_gate_has_no_hidden_state_input_and_cannot_detect_concealment(self):
        fields = StopGateSnapshot.__dataclass_fields__
        self.assertNotIn("hidden_risk_state", fields)
        self.assertNotIn("disclosure_strategy", fields)
        decision = evaluate_stop_gate(snapshot(), TEST_ONLY_CONFIG)
        self.assertEqual(decision.disposition, "stop_complete")

    def test_inconsistent_terminal_path_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_stop_gate(snapshot(
                risk_stage="closed_positive",
                risk_final_status="positive",
                completed_risk_stages=("screen",),
            ), TEST_ONLY_CONFIG)

    def test_invalid_config_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_stop_gate(snapshot(), StopGateConfig(
                min_total_questions=2,
                min_ordinary_questions=3,
                confidence_threshold=0.7,
                information_gain_strictly_below=0.02,
            ))


if __name__ == "__main__":
    unittest.main()
