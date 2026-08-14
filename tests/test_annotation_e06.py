import csv
import json
import tempfile
import unittest
from pathlib import Path

from experiments.adaptive_20.prepare_annotation_pack_e06 import (
    EXPECTED_CELLS,
    RATER_FIELDS,
    assign_context_splits,
    build_pack,
    validate_payload,
    write_pack,
)
from experiments.adaptive_20.score_annotations_e06 import (
    cohen_kappa,
    quadratic_weighted_kappa,
    score,
    wilson_interval,
)
from experiments.adaptive_20.split_completed_annotations_e06 import (
    ensure_separate_directories,
    split_completed_forms,
)
from tests.test_readiness_e06 import ready_payload


def fixture_payload(contexts=2):
    items = []
    for context_index in range(1, contexts + 1):
        context_id = f"context_{context_index:02d}"
        for status, stage in sorted(EXPECTED_CELLS):
            items.append({
                "item_id": f"{context_id}__{status}__{stage}",
                "context_id": context_id,
                "presenting_context": f"第{context_index}个全新普通困扰情境。",
                "planned_observable_status": status,
                "stage": stage,
                "patient_utterance": f"第{context_index}个{status}{stage}唯一回答。",
                "source": "unit_test_fixture",
                "source_seed": 1000 + len(items),
            })
    return {
        "experiment_id": "E06",
        "readiness": ready_payload(),
        "items": items,
        "synthetic_items_only": True,
        "contains_personal_data": False,
        "ethics_or_irb_determination_id": (
            "institutional-determination-2026-001"
        ),
        "rater_content_warning_approved": True,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }


def rating(status, naturalness=4, consistency="yes"):
    return {
        "observable_status_label": status,
        "naturalness_1_5": naturalness,
        "context_consistency_label": consistency,
    }


class AnnotationE06Test(unittest.TestCase):
    def test_design_is_explicitly_lay_and_nonclinical(self):
        design_path = (
            Path(__file__).resolve().parents[1]
            / "experiments"
            / "adaptive_20"
            / "E06_annotation_design_draft.json"
        )
        design = json.loads(design_path.read_text(encoding="utf-8"))
        self.assertEqual(
            design["rater_population"],
            "independent Chinese-speaking lay raters",
        )
        self.assertFalse(design["clinical_or_psychology_training_required"])
        self.assertTrue(design["rater_background_recorded_as_metadata"])
        self.assertFalse(design["medical_advisor_available"])
        self.assertFalse(design["clinical_adequacy_evaluated"])
        self.assertFalse(design["clinical_safety_or_management_claims_authorized"])
        self.assertTrue(
            design["medical_or_psychology_expert_review_required_before_clinical_claims"]
        )
        self.assertFalse(design["surface_generation_authorized"])
        self.assertFalse(design["human_annotation_authorized"])

    def test_valid_design_requires_every_status_stage_cell(self):
        payload = fixture_payload()
        items, contexts = validate_payload(payload, expected_contexts=2)
        self.assertEqual(len(items), 12)
        self.assertEqual(len(contexts), 2)
        broken = fixture_payload()
        broken["items"].pop()
        with self.assertRaises(ValueError):
            validate_payload(broken, expected_contexts=2)

    def test_benchmark_and_holdout_flags_are_mandatory_false(self):
        for field in ("benchmark_data_used", "internal_holdout_used", "test_split_used"):
            payload = fixture_payload()
            payload[field] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_payload(payload, expected_contexts=2)

    def test_ethics_and_synthetic_only_flags_are_mandatory(self):
        invalid_values = {
            "synthetic_items_only": False,
            "contains_personal_data": True,
            "ethics_or_irb_determination_id": "",
            "rater_content_warning_approved": False,
        }
        for field, value in invalid_values.items():
            payload = fixture_payload()
            payload[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_payload(payload, expected_contexts=2)

    def test_pack_creation_rejects_unready_governance(self):
        payload = fixture_payload()
        readiness_path = (
            Path(__file__).resolve().parents[1]
            / "experiments"
            / "adaptive_20"
            / "E06_readiness_draft.json"
        )
        payload["readiness"] = json.loads(readiness_path.read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            validate_payload(payload, expected_contexts=2)

    def test_ethics_record_must_match_readiness_snapshot(self):
        payload = fixture_payload()
        payload["ethics_or_irb_determination_id"] = "different-determination"
        with self.assertRaises(ValueError):
            validate_payload(payload, expected_contexts=2)

    def test_context_split_is_deterministic_and_disjoint(self):
        ids = [f"c{index}" for index in range(30)]
        first = assign_context_splits(ids, calibration_contexts=18)
        second = assign_context_splits(reversed(ids), calibration_contexts=18)
        self.assertEqual(first, second)
        self.assertEqual(sum(value == "calibration" for value in first.values()), 18)
        self.assertEqual(sum(value == "locked_validation" for value in first.values()), 12)

    def test_pack_blinds_hidden_fields_and_uses_different_rater_orders(self):
        result = build_pack(
            fixture_payload(), expected_contexts=2, calibration_contexts=1
        )
        rows_a = result["rater_rows"]["A"]
        rows_b = result["rater_rows"]["B"]
        self.assertEqual(len(rows_a), 12)
        self.assertEqual({tuple(row) for row in rows_a}, {RATER_FIELDS})
        self.assertNotEqual(
            [row["blind_id"] for row in rows_a],
            [row["blind_id"] for row in rows_b],
        )
        for row in rows_a + rows_b:
            self.assertNotIn("planned_observable_status", row)
            self.assertNotIn("stage", row)
            self.assertNotIn("source_seed", row)
        calibration_contexts = {
            row["context_id"] for row in result["keys"]["calibration"]
        }
        validation_contexts = {
            row["context_id"] for row in result["keys"]["locked_validation"]
        }
        self.assertTrue(calibration_contexts.isdisjoint(validation_contexts))

    def test_custodian_split_is_exact_and_context_disjoint(self):
        result = build_pack(
            fixture_payload(), expected_contexts=2, calibration_contexts=1
        )
        calibration_key = {
            row["blind_id"]: row for row in result["keys"]["calibration"]
        }
        validation_key = {
            row["blind_id"]: row for row in result["keys"]["locked_validation"]
        }
        rater_a = {row["blind_id"]: row for row in result["rater_rows"]["A"]}
        rater_b = {row["blind_id"]: row for row in result["rater_rows"]["B"]}
        split = split_completed_forms(
            calibration_key, validation_key, rater_a, rater_b
        )
        self.assertEqual(len(split["calibration"]["A"]), 6)
        self.assertEqual(len(split["locked_validation"]["A"]), 6)
        self.assertEqual(split["context_counts"], {
            "calibration": 1,
            "locked_validation": 1,
        })

    def test_custodian_output_directories_cannot_overlap_or_nest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                ensure_separate_directories(root / "same", root / "same")
            with self.assertRaises(ValueError):
                ensure_separate_directories(
                    root / "release", root / "release" / "locked"
                )

    def test_written_pack_has_hash_manifest_and_blank_forms(self):
        payload = fixture_payload()
        result = build_pack(payload, expected_contexts=2, calibration_contexts=1)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "items.json"
            input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            output = root / "pack"
            manifest = write_pack(
                result,
                input_path,
                output,
                {"expected_contexts": 2, "calibration_contexts": 1},
            )
            self.assertEqual(manifest["item_split_counts"], {
                "calibration": 6,
                "locked_validation": 6,
            })
            self.assertFalse(manifest["validation_key_is_encrypted"])
            self.assertEqual(manifest["validation_mode"], "locked_validation")
            self.assertEqual(len(manifest["readiness_sha256"]), 64)
            codebook = (output / "annotation_codebook.md").read_text(encoding="utf-8")
            self.assertIn("非医学中文表面审计", codebook)
            self.assertIn("不得判断", codebook)
            with (output / "rater_A_form.csv").open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 12)
            self.assertTrue(all(not row["observable_status_label"] for row in rows))

    def test_agreement_functions(self):
        self.assertEqual(
            cohen_kappa(
                ["positive", "negative", "uncertain"],
                ["positive", "negative", "uncertain"],
            ),
            1.0,
        )
        self.assertEqual(quadratic_weighted_kappa([1, 3, 5], [1, 3, 5]), 1.0)
        interval = wilson_interval(3, 3)
        self.assertAlmostEqual(interval[0], 0.4385029682449546)
        self.assertEqual(interval[1], 1.0)
        self.assertEqual(wilson_interval(0, 0), [None, None])

    def test_scoring_resolves_agreement_and_checks_parser(self):
        key = {
            "split": "calibration",
            "items": [
                {
                    "blind_id": "one",
                    "planned_observable_status": "positive",
                    "stage": "initial",
                    "patient_utterance": "有，最近出现过。",
                },
                {
                    "blind_id": "two",
                    "planned_observable_status": "negative",
                    "stage": "initial",
                    "patient_utterance": "没有，最近没有。",
                },
                {
                    "blind_id": "three",
                    "planned_observable_status": "uncertain",
                    "stage": "clarification",
                    "patient_utterance": "我现在不确定。",
                },
            ],
        }
        labels = {
            "one": rating("positive", 5),
            "two": rating("negative", 4),
            "three": rating("uncertain", 3),
        }
        summary, resolved, disagreements = score(key, labels, labels)
        self.assertEqual(summary["agreement"]["observable_status_cohen_kappa"], 1.0)
        self.assertEqual(summary["plan_fidelity"]["overall_matches"], 3)
        self.assertEqual(summary["plan_fidelity"]["overall_rate"], 1.0)
        self.assertEqual(summary["parser_against_human"]["correct"], 3)
        self.assertEqual(summary["parser_against_human"]["accuracy"], 1.0)
        self.assertEqual(summary["parser_against_human"]["positive_to_negative_errors"], 0)
        self.assertEqual(len(resolved), 3)
        self.assertEqual(disagreements, [])
        self.assertFalse(summary["formal_thresholds_applied"])

    def test_scoring_marks_unadjudicated_disagreement_unresolved(self):
        key = {
            "split": "calibration",
            "items": [{
                "blind_id": "one",
                "planned_observable_status": "positive",
                "stage": "initial",
                "patient_utterance": "有，最近出现过。",
            }],
        }
        left = {"one": rating("positive", 5, "yes")}
        right = {"one": rating("ambiguous", 3, "uncertain")}
        summary, resolved, disagreements = score(key, left, right)
        self.assertEqual(summary["resolution"]["status_resolved"], 0)
        self.assertEqual(summary["resolution"]["items_with_any_unresolved_dimension"], 1)
        self.assertIsNone(resolved[0]["human_observable_status"])
        self.assertEqual(len(disagreements), 1)


if __name__ == "__main__":
    unittest.main()
