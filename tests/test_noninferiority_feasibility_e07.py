import csv
import hashlib
import json
import unittest
from pathlib import Path

from experiments.adaptive_20.audit_noninferiority_feasibility_e07 import (
    DEFAULT_CONFIG,
    approximate_power,
    build_audit,
    paired_difference_variance,
    required_eligible_cases,
    required_total_cases,
    validate_config,
)


ROOT = Path(__file__).resolve().parents[1]


class NoninferiorityFeasibilityE07Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))

    def test_paired_variance_and_planning_count(self):
        self.assertAlmostEqual(paired_difference_variance(0.2, -0.01), 0.1999)
        needed = required_eligible_cases(0.05, 0.2, 0.0, 0.8)
        self.assertEqual(needed, 628)
        self.assertGreaterEqual(approximate_power(needed, 0.05, 0.2, 0.0), 0.8)
        self.assertLess(approximate_power(needed - 1, 0.05, 0.2, 0.0), 0.8)

    def test_total_count_rounds_up_and_impossible_null_returns_none(self):
        self.assertEqual(required_total_cases(628, 0.5), 1256)
        self.assertEqual(required_total_cases(628, 0.6), 1047)
        self.assertIsNone(required_eligible_cases(0.02, 0.2, -0.02, 0.8))

    def test_invalid_scenarios_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "cannot exceed discordance"):
            required_eligible_cases(0.05, 0.01, -0.02, 0.8)
        with self.assertRaisesRegex(ValueError, "target_power"):
            required_eligible_cases(0.05, 0.1, 0.0, 0.5)
        with self.assertRaisesRegex(ValueError, "eligible_rate"):
            required_total_cases(100, 0.0)

    def test_config_contains_only_aggregate_split_evidence_and_no_authorization(self):
        validate_config(self.config)
        public = self.config["public_dataset_metadata_snapshot"]
        self.assertEqual(public["splits"], {"train": 14000, "validation": 1000})
        self.assertFalse(public["test_split_present"])
        self.assertFalse(public["case_content_downloaded_for_this_audit"])
        governance = self.config["governance"]
        self.assertTrue(governance["no_patient_ids_read"])
        self.assertTrue(governance["no_case_content_read"])
        self.assertTrue(governance["no_internal_holdout_read"])
        self.assertTrue(governance["no_model_call"])
        self.assertTrue(governance["does_not_freeze_a_margin"])
        self.assertTrue(governance["does_not_authorize_model_execution"])

    def test_audit_fails_closed_and_does_not_promote_calibration(self):
        result, rows = build_audit(self.config)
        self.assertEqual(len(rows), 96)
        self.assertEqual(
            result["status"], "fail_closed_current_confirmatory_plan_not_feasible"
        )
        pools = {row["pool_id"]: row for row in result["pool_audits"]}
        self.assertFalse(pools["calibration100"]["confirmatory_noninferiority_role_supported"])
        self.assertFalse(pools["internal_holdout50"]["meets_permissive_reference"])
        self.assertLess(
            pools["internal_holdout50"]["maximum_estimated_eligible_in_audited_range"],
            pools["internal_holdout50"]["permissive_reference_required_eligible"],
        )
        self.assertFalse(result["decision"]["model_execution_authorized"])
        self.assertEqual(result["leakage_statement"]["model_calls"], 0)

    def test_committed_outputs_match_fresh_in_memory_audit(self):
        expected, rows = build_audit(self.config)
        committed = json.loads((
            ROOT / self.config["outputs"]["json"]
        ).read_text(encoding="utf-8"))
        self.assertEqual(committed, expected)
        csv_path = ROOT / self.config["outputs"]["csv"]
        csv_bytes = csv_path.read_bytes()
        self.assertNotIn(b"\r", csv_bytes)
        self.assertTrue(csv_bytes.endswith(b"\n"))
        with csv_path.open(
            encoding="utf-8", newline=""
        ) as handle:
            csv_rows = list(csv.DictReader(handle))
        self.assertEqual(len(csv_rows), len(rows))
        report = (ROOT / self.config["outputs"]["markdown"]).read_text(encoding="utf-8")
        self.assertIn("FAIL-CLOSED", report)
        self.assertIn("no `test` split", report)
        self.assertIn("must not carry", report)


    def test_design_references_exact_audit_artifacts(self):
        design = json.loads((
            ROOT / "experiments/adaptive_20/E07_stop_gate_design_draft.json"
        ).read_text(encoding="utf-8"))
        audit = design["statistical_feasibility_audit"]
        for path_key, sha_key in (
            ("config", "config_sha256"),
            ("implementation", "implementation_sha256"),
            ("result", "result_sha256"),
            ("csv", "csv_sha256"),
            ("report", "report_sha256"),
        ):
            self.assertEqual(
                hashlib.sha256((ROOT / audit[path_key]).read_bytes()).hexdigest(),
                audit[sha_key],
            )
        self.assertEqual(audit["status"], "fail_closed_current_confirmatory_plan_not_feasible")
        self.assertFalse(audit["published_test_split_present"])
        self.assertFalse(audit["confirmatory_evaluation_source_available"])
        self.assertFalse(audit["margin_frozen"])
        self.assertFalse(audit["model_execution_authorized"])
        self.assertEqual(audit["model_calls"], 0)


if __name__ == "__main__":
    unittest.main()
