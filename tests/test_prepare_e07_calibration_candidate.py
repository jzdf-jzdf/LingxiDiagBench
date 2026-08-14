import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path

from experiments.adaptive_20.prepare_e07_calibration_candidate import (
    CALIBRATION_PER_CLASS,
    FOUR_CLASS_LABELS,
    EXPECTED_PARENT_FIT_COUNT,
    build_candidate_split,
    build_manifest,
    validate_parent_manifest,
)


ROOT = Path(__file__).resolve().parents[1]


def synthetic_rows(per_class=30):
    return [
        {"patient_id": f"{label}-{index:03d}", "four_class_label": label,
         "icd_clf_label": ["F32"], "PresentIllnessHistory": "control"}
        for label in FOUR_CLASS_LABELS
        for index in range(per_class)
    ]


class PrepareE07CalibrationCandidateTest(unittest.TestCase):
    def test_split_is_balanced_disjoint_complete_and_order_invariant(self):
        rows = synthetic_rows()
        eligible = {row["patient_id"] for row in rows}
        fit_a, calibration_a = build_candidate_split(rows, eligible)
        fit_b, calibration_b = build_candidate_split(list(reversed(rows)), reversed(sorted(eligible)))

        self.assertEqual(
            {row["patient_id"] for row in fit_a},
            {row["patient_id"] for row in fit_b},
        )
        calibration_ids = {row["patient_id"] for row in calibration_a}
        self.assertEqual(
            calibration_ids, {row["patient_id"] for row in calibration_b}
        )
        self.assertFalse(calibration_ids.intersection(
            row["patient_id"] for row in fit_a
        ))
        self.assertEqual(len(fit_a) + len(calibration_a), len(rows))
        self.assertEqual(
            Counter(row["four_class_label"] for row in calibration_a),
            Counter({label: CALIBRATION_PER_CLASS for label in FOUR_CLASS_LABELS}),
        )

    def test_duplicate_source_id_is_rejected(self):
        rows = synthetic_rows()
        with self.assertRaisesRegex(ValueError, "duplicate patient_id"):
            build_candidate_split(rows + [dict(rows[0])], {
                row["patient_id"] for row in rows
            })

    def test_unknown_or_too_small_class_is_rejected(self):
        rows = synthetic_rows(per_class=CALIBRATION_PER_CLASS)
        eligible = {row["patient_id"] for row in rows}
        with self.assertRaisesRegex(ValueError, "retain at least one fit row"):
            build_candidate_split(rows, eligible)

        rows = synthetic_rows()
        rows[0]["four_class_label"] = "Unexpected"
        with self.assertRaisesRegex(ValueError, "unexpected four_class_label"):
            build_candidate_split(rows, {row["patient_id"] for row in rows})

    def test_parent_manifest_validation_is_fail_closed(self):
        payload = {
            "policy_fit_count": EXPECTED_PARENT_FIT_COUNT,
            "test_split_used": False,
            "pairwise_overlap": {"fit_dev": 0, "fit_holdout": 0, "dev_holdout": 0},
            "policy_fit_patient_ids": [str(index) for index in range(930)],
        }
        self.assertEqual(len(validate_parent_manifest(payload)), 930)
        for field, value in (
            ("policy_fit_count", 929),
            ("test_split_used", True),
            ("pairwise_overlap", {"fit_dev": 1, "fit_holdout": 0,
                                  "dev_holdout": 0}),
        ):
            broken = dict(payload)
            broken[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_parent_manifest(broken)

    def test_real_fit_side_has_expected_candidate_shape_without_holdout_content(self):
        experiment = ROOT / "experiments/adaptive_20"
        parent = json.loads((experiment / "paper_split_manifest.json").read_text(
            encoding="utf-8"
        ))
        eligible = validate_parent_manifest(parent)
        samples = json.loads((
            ROOT / "raw_data/LingxiDiag-16K_validation_data.json"
        ).read_text(encoding="utf-8"))
        fit_rows, calibration_rows = build_candidate_split(samples, eligible)

        self.assertEqual(len(fit_rows), 830)
        self.assertEqual(len(calibration_rows), 100)
        self.assertEqual(
            Counter(row["four_class_label"] for row in calibration_rows),
            Counter({label: 25 for label in FOUR_CLASS_LABELS}),
        )
        manifest = build_manifest(
            fit_rows,
            calibration_rows,
            source_sha256="source",
            parent_manifest_sha256="parent",
            stats_sha256="stats",
        )
        self.assertFalse(manifest["calibration_cases_materialized"])
        self.assertFalse(manifest["formal_model_run_authorized"])
        self.assertFalse(manifest["internal_holdout_case_file_read"])
        self.assertFalse(manifest["internal_holdout_used"])
        self.assertFalse(manifest["official_test_used"])


    def test_committed_candidate_artifacts_match_design_and_are_not_authorization(self):
        experiment = ROOT / "experiments/adaptive_20"
        manifest_path = experiment / "E07_calibration_split_candidate.json"
        stats_path = experiment / "policy_stats_e07_fit830_candidate.json"
        design = json.loads((experiment / "E07_stop_gate_design_draft.json").read_text(
            encoding="utf-8"
        ))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        stats = json.loads(stats_path.read_text(encoding="utf-8"))

        manifest_sha256 = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        stats_sha256 = hashlib.sha256(stats_path.read_bytes()).hexdigest()
        self.assertEqual(
            design["calibration_split_candidate"]["manifest_sha256"],
            manifest_sha256,
        )
        self.assertEqual(
            manifest["policy_stats_e07_fit830_candidate_sha256"], stats_sha256
        )
        self.assertEqual(stats["training_samples"], 830)
        self.assertEqual(manifest["e07_policy_fit_count"], 830)
        self.assertEqual(manifest["e07_calibration_count"], 100)
        self.assertEqual(manifest["fit_calibration_overlap"], 0)
        for field in (
            "calibration_cases_materialized",
            "numeric_thresholds_frozen",
            "diagnostic_noninferiority_margin_frozen",
            "formal_preregistration_complete",
            "formal_model_run_authorized",
            "benchmark_dialogue_run",
            "internal_holdout_case_file_read",
            "internal_holdout_used",
            "official_test_used",
        ):
            self.assertFalse(manifest[field], field)
        layers = design["planned_comparison_layers"]
        self.assertEqual(
            set(layers["diagnostic_stopping_on_observable_negative_paths"]),
            {
                "S0_fixed_budget",
                "S1_confidence_only",
                "S2_confidence_low_information_gain",
                "S3_stability_enhanced",
            },
        )


if __name__ == "__main__":
    unittest.main()
