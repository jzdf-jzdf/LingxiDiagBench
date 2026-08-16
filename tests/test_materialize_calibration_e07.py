import json
import unittest
from pathlib import Path

from experiments.adaptive_20.materialize_calibration_e07 import (
    MATERIALIZATION_STATUS,
    build_materialized_rows,
    validate_materialization_authorization,
)
from experiments.adaptive_20.run_runtime_smoke_e07 import (
    AUTHORIZATION_SCOPE,
    EXPECTED_CANDIDATE_SHA256,
    EXPECTED_RUNTIME_CONFIG_SHA256,
    EXPECTED_SMOKE_CASE_ID,
    select_smoke_case_id,
)


ROOT = Path(__file__).resolve().parents[1]


def materialization_authorization():
    return {
        "schema_version": 1,
        "experiment_id": "E07",
        "status": MATERIALIZATION_STATUS,
        "authorized": True,
        "authorized_by": "wyq",
        "authorized_at": "2026-08-16T00:00:00+08:00",
        "authorization_source": "explicit_user_confirmation",
        "authorization_scope": AUTHORIZATION_SCOPE,
        "candidate_manifest_sha256": EXPECTED_CANDIDATE_SHA256,
        "runtime_config_sha256": EXPECTED_RUNTIME_CONFIG_SHA256,
        "materialization_authorized": True,
        "one_case_smoke_authorized": True,
        "materialized_calibration_file": (
            "raw_data/E07_calibration100_authorized.json"
        ),
        "smoke_case_id": EXPECTED_SMOKE_CASE_ID,
        "threshold_selection_authorized": False,
        "internal_holdout_used": False,
        "official_test_used": False,
    }


class MaterializeCalibrationE07Test(unittest.TestCase):
    def test_repository_template_is_deliberately_not_authorized(self):
        template = json.loads((
            ROOT
            / "experiments/adaptive_20/E07_materialization_authorization_template.json"
        ).read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ValueError, "status"):
            validate_materialization_authorization(template)

    def test_materialization_requires_explicit_narrow_authorization(self):
        valid = materialization_authorization()
        validate_materialization_authorization(valid)
        for key, invalid in (
            ("authorized", False),
            ("authorization_source", "inferred"),
            ("materialization_authorized", False),
            ("one_case_smoke_authorized", False),
            ("threshold_selection_authorized", True),
            ("internal_holdout_used", True),
            ("official_test_used", True),
        ):
            payload = dict(valid)
            payload[key] = invalid
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_materialization_authorization(payload)

    def test_materialization_is_exact_and_candidate_ordered(self):
        labels = ("Anxiety", "Depression", "Mixed", "Others")
        rows = []
        ids = []
        for label in labels:
            for index in range(25):
                patient_id = f"{label}-{index:02d}"
                rows.append({
                    "patient_id": patient_id,
                    "four_class_label": label,
                    "marker": index,
                })
                ids.append(patient_id)
        # This helper uses the globally frozen smoke ID, so substitute it for
        # one fake ID while preserving a balanced 100-row fixture.
        ids[0] = EXPECTED_SMOKE_CASE_ID
        rows[0]["patient_id"] = EXPECTED_SMOKE_CASE_ID
        materialized = build_materialized_rows(list(reversed(rows)), ids)
        self.assertEqual(
            [row["patient_id"] for row in materialized], ids
        )
        self.assertEqual(len(materialized), 100)
        with self.assertRaisesRegex(ValueError, "missing from source"):
            build_materialized_rows(rows[1:], ids)

    def test_smoke_id_is_frozen_from_candidate_ids_before_case_access(self):
        candidate = json.loads((
            ROOT / "experiments/adaptive_20/E07_calibration_split_candidate.json"
        ).read_text(encoding="utf-8"))
        ids = candidate["e07_calibration_patient_ids"]
        self.assertEqual(select_smoke_case_id(ids), EXPECTED_SMOKE_CASE_ID)
        self.assertEqual(EXPECTED_SMOKE_CASE_ID, "372137789")


if __name__ == "__main__":
    unittest.main()
