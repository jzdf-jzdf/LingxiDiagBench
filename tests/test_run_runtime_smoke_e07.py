import subprocess
import unittest
from pathlib import Path

from experiments.adaptive_20.analyze_runtime_smoke_e07 import analyze_smoke
from experiments.adaptive_20.run_runtime_smoke_e07 import (
    AUTHORIZATION_SCOPE,
    EXPECTED_CANDIDATE_SHA256,
    EXPECTED_RUNTIME_CONFIG_SHA256,
    EXPECTED_SMOKE_CASE_ID,
    load_authorized_smoke_case,
    validate_authorization,
    validate_calibration_rows,
)


ROOT = Path(__file__).resolve().parents[1]


def authorized_payload():
    return {
        "schema_version": 1,
        "experiment_id": "E07",
        "status": "authorized_one_case_runtime_smoke",
        "authorized": True,
        "authorized_by": "wyq",
        "authorized_at": "2026-08-16T00:00:00+08:00",
        "authorization_source": "explicit_user_confirmation",
        "authorization_scope": AUTHORIZATION_SCOPE,
        "candidate_manifest_sha256": EXPECTED_CANDIDATE_SHA256,
        "runtime_config_sha256": EXPECTED_RUNTIME_CONFIG_SHA256,
        "materialized_calibration_file": "raw_data/fake.json",
        "materialized_calibration_sha256": "a" * 64,
        "calibration_cases_materialized": True,
        "smoke_case_id": EXPECTED_SMOKE_CASE_ID,
        "model_smoke_repeats": 2,
        "threshold_selection_authorized": False,
        "internal_holdout_used": False,
        "official_test_used": False,
    }


def calibration_rows():
    rows = []
    for label in ("Anxiety", "Depression", "Mixed", "Others"):
        for index in range(25):
            rows.append({
                "patient_id": f"{label}-{index:02d}",
                "four_class_label": label,
            })
    return rows


def repeat_payload(number, signature="b" * 64):
    return {
        "schema_version": 1,
        "experiment_id": "E07",
        "run_type": "one_case_runtime_smoke_not_threshold_selection",
        "repeat": number,
        "case_id": "Anxiety-00",
        "authorization_sha256": "c" * 64,
        "candidate_manifest_sha256": EXPECTED_CANDIDATE_SHA256,
        "runtime_config_sha256": EXPECTED_RUNTIME_CONFIG_SHA256,
        "materialized_calibration_sha256": "a" * 64,
        "threshold_selection_authorized": False,
        "internal_holdout_used": False,
        "official_test_used": False,
        "trajectory": {
            "prefixes": [{"index": index} for index in range(6)],
            "artifact_sha256_excluding_this_field": signature,
        },
    }


class RunRuntimeSmokeE07Test(unittest.TestCase):
    def test_repository_template_is_deliberately_not_authorized(self):
        template = (
            ROOT / "experiments/adaptive_20/E07_smoke_authorization_template.json"
        )
        with self.assertRaisesRegex(ValueError, "status"):
            load_authorized_smoke_case(template)

    def test_authorization_requires_every_boundary_and_explicit_source(self):
        valid = authorized_payload()
        validate_authorization(
            valid,
            candidate_manifest_sha256=EXPECTED_CANDIDATE_SHA256,
            runtime_config_sha256=EXPECTED_RUNTIME_CONFIG_SHA256,
        )
        for key, invalid in (
            ("authorized", False),
            ("authorization_source", "inferred"),
            ("threshold_selection_authorized", True),
            ("internal_holdout_used", True),
            ("official_test_used", True),
            ("model_smoke_repeats", 1),
        ):
            payload = dict(valid)
            payload[key] = invalid
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_authorization(
                    payload,
                    candidate_manifest_sha256=EXPECTED_CANDIDATE_SHA256,
                    runtime_config_sha256=EXPECTED_RUNTIME_CONFIG_SHA256,
                )

    def test_materialized_rows_must_match_all_100_balanced_ids(self):
        rows = calibration_rows()
        expected = [row["patient_id"] for row in rows]
        chosen = validate_calibration_rows(
            rows, expected_ids=expected, smoke_case_id="Anxiety-00"
        )
        self.assertEqual(chosen["four_class_label"], "Anxiety")
        with self.assertRaisesRegex(ValueError, "exactly 100"):
            validate_calibration_rows(
                rows[:-1], expected_ids=expected, smoke_case_id="Anxiety-00"
            )
        changed = [dict(row) for row in rows]
        changed[0]["patient_id"] = "unexpected"
        with self.assertRaisesRegex(ValueError, "IDs differ"):
            validate_calibration_rows(
                changed, expected_ids=expected, smoke_case_id="Anxiety-00"
            )

    def test_repeat_audit_requires_exact_signature_and_shutdown(self):
        environment = {
            "model_started": True,
            "model_stopped": True,
            "port_9060_before": "closed",
            "port_9060_after_shutdown": "closed",
            "gpu0_idle_before": True,
            "gpu0_idle_after_shutdown": True,
        }
        summary = analyze_smoke(
            repeat_payload(1), repeat_payload(2), environment
        )
        self.assertTrue(summary["passed"])
        self.assertFalse(summary["runtime_frozen_by_this_gate"])
        with self.assertRaisesRegex(ValueError, "signatures differ"):
            analyze_smoke(
                repeat_payload(1), repeat_payload(2, "d" * 64), environment
            )
        unsafe = dict(environment)
        unsafe["model_stopped"] = False
        with self.assertRaisesRegex(ValueError, "model_stopped"):
            analyze_smoke(repeat_payload(1), repeat_payload(2), unsafe)

    def test_shell_is_syntax_valid_and_no_argument_path_cannot_launch(self):
        script = ROOT / "experiments/adaptive_20/run_e07_runtime_smoke.sh"
        syntax = subprocess.run(
            ["bash", "-n", str(script)], capture_output=True, text=True
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        no_args = subprocess.run(
            ["bash", str(script)], capture_output=True, text=True
        )
        self.assertEqual(no_args.returncode, 2)
        source = script.read_text(encoding="utf-8")
        self.assertLess(source.index("--validate-only"), source.index("port_state()"))
        self.assertLess(source.index("trap cleanup"), source.index("setsid env"))
        self.assertIn("VLLM_BATCH_INVARIANT=1", source)
        self.assertIn("--attention-backend FLASH_ATTN", source)
        self.assertIn("stop_model", source)


if __name__ == "__main__":
    unittest.main()
