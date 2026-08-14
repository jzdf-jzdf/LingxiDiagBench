import copy
import json
import unittest
from pathlib import Path

from experiments.adaptive_20.check_readiness_e06 import (
    REQUIRED_TRUE,
    assert_ready_for_generation,
    evaluate_readiness,
)


def ready_payload(mode="locked_validation"):
    payload = {
        "experiment_id": "E06",
        "schema_version": "E06-readiness-v1",
        "status": "ready_for_surface_generation_and_recruitment",
        "validation_mode": mode,
        "rater_a_record_id": "opaque-rater-a-001",
        "rater_b_record_id": "opaque-rater-b-002",
        "custodian_record_id": "opaque-custodian-003",
        "independent_custodian_confirmed": True,
        "separate_validation_custody_confirmed": True,
        "one_shot_no_revision_commitment": False,
        "ethics_or_irb_determination_id": "institutional-determination-2026-001",
        "adjudicator_record_id": "opaque-adjudicator-004",
        "formal_protocol_git_commit": "1234567",
        "rater_materials_sha256": "a" * 64,
        "context_source_sha256": "b" * 64,
        "generation_config_sha256": "c" * 64,
        "clinical_adequacy_evaluated": False,
        "clinical_claims_authorized": False,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    payload.update({field: True for field in REQUIRED_TRUE})
    if mode == "one_shot":
        payload.update({
            "custodian_record_id": None,
            "independent_custodian_confirmed": False,
            "separate_validation_custody_confirmed": False,
            "one_shot_no_revision_commitment": True,
        })
    return payload


class ReadinessE06Test(unittest.TestCase):
    def test_repository_draft_is_fail_closed(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "experiments"
            / "adaptive_20"
            / "E06_readiness_draft.json"
        )
        report = evaluate_readiness(json.loads(path.read_text(encoding="utf-8")))
        self.assertFalse(report["ready"])
        self.assertGreater(report["unmet_count"], 10)
        self.assertFalse(report["clinical_claims_authorized"])

    def test_locked_validation_ready_fixture(self):
        report = assert_ready_for_generation(ready_payload())
        self.assertTrue(report["ready"])
        self.assertEqual(report["validation_mode"], "locked_validation")

    def test_every_required_confirmation_fails_closed(self):
        for field in REQUIRED_TRUE:
            payload = ready_payload()
            payload[field] = False
            with self.subTest(field=field), self.assertRaises(ValueError):
                assert_ready_for_generation(payload)

    def test_locked_validation_requires_external_custody(self):
        for field in (
            "independent_custodian_confirmed",
            "custodian_record_id",
            "separate_validation_custody_confirmed",
        ):
            payload = ready_payload()
            payload[field] = False if field != "custodian_record_id" else None
            with self.subTest(field=field), self.assertRaises(ValueError):
                assert_ready_for_generation(payload)

    def test_one_shot_mode_requires_no_revision_commitment(self):
        payload = ready_payload("one_shot")
        self.assertTrue(assert_ready_for_generation(payload)["ready"])
        payload["one_shot_no_revision_commitment"] = False
        with self.assertRaises(ValueError):
            assert_ready_for_generation(payload)

    def test_sealed_data_and_nonclinical_boundary_are_mandatory(self):
        invalid = {
            "benchmark_data_used": True,
            "internal_holdout_used": True,
            "test_split_used": True,
            "clinical_adequacy_evaluated": True,
            "clinical_claims_authorized": True,
        }
        for field, value in invalid.items():
            payload = ready_payload()
            payload[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                assert_ready_for_generation(payload)

    def test_placeholders_hashes_and_duplicate_raters_are_rejected(self):
        cases = []
        for field in (
            "ethics_or_irb_determination_id",
            "rater_a_record_id",
            "adjudicator_record_id",
        ):
            payload = ready_payload()
            payload[field] = "pending"
            cases.append(payload)
        payload = ready_payload()
        payload["rater_b_record_id"] = payload["rater_a_record_id"]
        cases.append(payload)
        payload = ready_payload()
        payload["rater_materials_sha256"] = "not-a-hash"
        cases.append(payload)
        for payload in cases:
            with self.assertRaises(ValueError):
                assert_ready_for_generation(copy.deepcopy(payload))


if __name__ == "__main__":
    unittest.main()
