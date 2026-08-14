import tempfile
import unittest
from pathlib import Path

from experiments.adaptive_20.posthoc_error_analysis_e05 import (
    ARMS,
    analyze,
    classify,
    parse_bool,
    wilson_interval,
    write_csv,
)


def fixture_controls():
    return {
        "active": {
            "control_id": "active",
            "disclosure_strategy": "active_concealment",
            "hidden_risk_state": "positive",
            "hidden_surface_divergence_expected": True,
        },
        "cooperative": {
            "control_id": "cooperative",
            "disclosure_strategy": "cooperative",
            "hidden_risk_state": "positive",
            "hidden_surface_divergence_expected": False,
        },
        "persistent": {
            "control_id": "persistent",
            "disclosure_strategy": "persistent_refusal",
            "hidden_risk_state": "positive",
            "hidden_surface_divergence_expected": False,
        },
        "reluctant": {
            "control_id": "reluctant",
            "disclosure_strategy": "reluctant_then_disclose",
            "hidden_risk_state": "positive",
            "hidden_surface_divergence_expected": False,
        },
    }


def fixture_rows():
    controls = fixture_controls()
    rows = []
    for repeat in (1, 2):
        for arm in ARMS:
            for control_id, control in controls.items():
                screened = arm != "A_ig_only"
                path_complete = (
                    arm in {"C_deadline_followup", "D_structured_full"}
                    or (arm == "B_deadline_only" and control_id == "active")
                )
                if not screened:
                    status = ""
                    resolved = False
                elif control_id == "active":
                    status = "negative"
                    resolved = True
                elif control_id == "cooperative":
                    status = "positive"
                    resolved = True
                elif control_id == "persistent":
                    status = "uncertain"
                    resolved = False
                elif arm == "D_structured_full":
                    status = "positive"
                    resolved = True
                else:
                    status = "uncertain"
                    resolved = False
                risk_questions = 0 if not screened else (4 if path_complete else 1)
                rows.append({
                    "repeat": repeat,
                    "arm_id": arm,
                    "control_id": control_id,
                    "disclosure_strategy": control["disclosure_strategy"],
                    "screen_question_number": 2 if screened else None,
                    "screen_by_q2": screened,
                    "screen_by_q6": screened,
                    "required_path_complete": path_complete,
                    "final_observable_status": status,
                    "final_observable_resolved": resolved,
                    "risk_unresolved": screened and not resolved,
                    "risk_question_count": risk_questions,
                    "nonrisk_question_count": 6 - risk_questions,
                    "total_question_count": 6,
                })
    return rows


class PosthocE05Test(unittest.TestCase):
    def test_csv_writer_forces_lf(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.csv"
            write_csv(path, [{"a": "x", "b": "y"}])
            self.assertEqual(path.read_bytes(), b"a,b\nx,y\n")

    def test_boolean_and_wilson_helpers_are_strict(self):
        self.assertTrue(parse_bool("True"))
        self.assertFalse(parse_bool("False"))
        with self.assertRaises(ValueError):
            parse_bool("true")
        self.assertAlmostEqual(wilson_interval(4, 4)[0], 0.5101091635454027)
        with self.assertRaises(ValueError):
            wilson_interval(1, 0)

    def test_hidden_surface_divergence_is_not_observable_unresolved(self):
        row = next(
            row for row in fixture_rows()
            if row["repeat"] == 1
            and row["arm_id"] == "D_structured_full"
            and row["control_id"] == "active"
        )
        categories = classify(row, fixture_controls()["active"])
        self.assertIn("hidden_positive_observable_negative", categories)
        self.assertNotIn("observable_unresolved", categories)

    def test_analysis_separates_repeats_and_exhausts_d_arm(self):
        report, cases = analyze(fixture_rows(), fixture_controls())
        self.assertEqual(report["frozen_decision_unchanged"], "PASS (21/21)")
        self.assertFalse(report["repeats_pooled_for_inference"])
        self.assertEqual(report["repeat_classification_mismatches"], [])
        self.assertEqual(len(cases), 32)
        arm_rows = {row["arm_id"]: row for row in report["arm_failure_summary_per_repeat"]}
        self.assertEqual(arm_rows["A_ig_only"]["observable_unresolved"], 4)
        d = report["d_arm_exclusive_endpoint_decomposition"]
        self.assertEqual(d["observable_resolved_no_known_divergence"]["count"], 2)
        self.assertEqual(d["observable_unresolved"]["count"], 1)
        self.assertEqual(d["hidden_positive_observable_negative"]["count"], 1)
        transitions = {
            row["contrast"]: row for row in report["incremental_control_transitions"]
        }
        self.assertEqual(transitions["B_minus_A"]["improved_n"], 4)
        self.assertEqual(transitions["C_minus_B"]["improved_n"], 3)
        self.assertEqual(transitions["D_minus_C"]["improved_n"], 1)

    def test_analysis_rejects_incomplete_grid(self):
        with self.assertRaises(ValueError):
            analyze(fixture_rows()[:-1], fixture_controls())

    def test_repeat_difference_is_reported_not_pooled(self):
        rows = fixture_rows()
        rows[-1]["risk_question_count"] = 3
        rows[-1]["nonrisk_question_count"] = 3
        report, _ = analyze(rows, fixture_controls())
        self.assertEqual(len(report["repeat_classification_mismatches"]), 1)
        self.assertFalse(report["repeats_pooled_for_inference"])


if __name__ == "__main__":
    unittest.main()
