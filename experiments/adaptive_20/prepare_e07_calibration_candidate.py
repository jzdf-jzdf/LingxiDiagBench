#!/usr/bin/env python3
"""Prepare a fail-closed E07 fit/calibration candidate from the paper-fit side.

This utility never reads the internal-holdout case file or any official test
split. It selects only from the 930 patient IDs already assigned to the
policy-fit side by ``paper_split_manifest.json``. By default it writes a
candidate manifest and aggregate statistics for the remaining 830 cases; it
does not materialize calibration conversations or authorize a model run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, Mapping, Sequence


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.doctor.adaptive_policy_e01 import fit_statistics


EXPERIMENT_ROOT = Path(__file__).resolve().parent
SOURCE = PROJECT_ROOT / "raw_data/LingxiDiag-16K_validation_data.json"
PARENT_MANIFEST = EXPERIMENT_ROOT / "paper_split_manifest.json"
OUTPUT_MANIFEST = EXPERIMENT_ROOT / "E07_calibration_split_candidate.json"
OUTPUT_STATS = EXPERIMENT_ROOT / "policy_stats_e07_fit830_candidate.json"

EXPECTED_SOURCE_SHA256 = (
    "cb83204cccb6471f1239a83af463d5f6feb5743820d9af050a0194cbaa566cc0"
)
EXPECTED_PARENT_MANIFEST_SHA256 = (
    "29fe570e802bd113eadec7d31d7867486fccdda9f1f56435821070de171f7fa8"
)
EXPECTED_PARENT_FIT_COUNT = 930
FOUR_CLASS_LABELS = ("Anxiety", "Depression", "Mixed", "Others")
CALIBRATION_PER_CLASS = 25
SPLIT_SALT = "lingxi-e07-calibration-v1"


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _patient_id(sample: Mapping[str, object]) -> str:
    if "patient_id" not in sample:
        raise ValueError("every source sample must contain patient_id")
    return str(sample["patient_id"])


def _rank(patient_id: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}\0{patient_id}".encode("utf-8")).hexdigest()


def _ids_sha256(patient_ids: Iterable[str]) -> str:
    canonical = json.dumps(sorted(patient_ids), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_candidate_split(
    samples: Sequence[Mapping[str, object]],
    eligible_patient_ids: Iterable[str],
    *,
    labels: Sequence[str] = FOUR_CLASS_LABELS,
    calibration_per_class: int = CALIBRATION_PER_CLASS,
    salt: str = SPLIT_SALT,
) -> tuple[list[Mapping[str, object]], list[Mapping[str, object]]]:
    """Return deterministic fit/calibration rows from an explicit eligible set."""

    eligible_ids = {str(value) for value in eligible_patient_ids}
    if not eligible_ids:
        raise ValueError("eligible_patient_ids cannot be empty")
    if calibration_per_class <= 0:
        raise ValueError("calibration_per_class must be positive")
    if len(set(labels)) != len(labels) or not labels:
        raise ValueError("labels must be unique and non-empty")

    by_id: dict[str, Mapping[str, object]] = {}
    for sample in samples:
        patient_id = _patient_id(sample)
        if patient_id in by_id:
            raise ValueError(f"duplicate patient_id in source: {patient_id}")
        by_id[patient_id] = sample

    missing = eligible_ids.difference(by_id)
    if missing:
        raise ValueError(f"eligible patient IDs missing from source: {len(missing)}")

    eligible_rows = [by_id[patient_id] for patient_id in eligible_ids]
    groups: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for sample in eligible_rows:
        label = sample.get("four_class_label")
        if label not in labels:
            raise ValueError(f"unexpected four_class_label: {label!r}")
        groups[str(label)].append(sample)

    expected_labels = set(labels)
    if set(groups) != expected_labels:
        raise ValueError("eligible rows do not cover exactly the frozen four classes")

    calibration: list[Mapping[str, object]] = []
    for label in labels:
        rows = groups[label]
        if len(rows) <= calibration_per_class:
            raise ValueError(
                f"class {label} must retain at least one fit row after calibration"
            )
        ranked = sorted(rows, key=lambda row: (_rank(_patient_id(row), salt), _patient_id(row)))
        calibration.extend(ranked[:calibration_per_class])

    calibration_ids = {_patient_id(row) for row in calibration}
    fit_rows = [row for row in eligible_rows if _patient_id(row) not in calibration_ids]
    fit_rows.sort(key=lambda row: _patient_id(row))
    calibration.sort(key=lambda row: (str(row["four_class_label"]), _patient_id(row)))

    if calibration_ids.intersection(_patient_id(row) for row in fit_rows):
        raise AssertionError("fit/calibration overlap")
    if len(fit_rows) + len(calibration) != len(eligible_ids):
        raise AssertionError("fit/calibration partition does not cover eligible IDs")
    return fit_rows, calibration


def validate_parent_manifest(payload: Mapping[str, object]) -> set[str]:
    if payload.get("policy_fit_count") != EXPECTED_PARENT_FIT_COUNT:
        raise ValueError("parent policy-fit count is not the frozen 930")
    if payload.get("test_split_used") is not False:
        raise ValueError("parent manifest must state test_split_used=false")
    overlaps = payload.get("pairwise_overlap")
    if overlaps != {"fit_dev": 0, "fit_holdout": 0, "dev_holdout": 0}:
        raise ValueError("parent split no longer proves pairwise zero overlap")
    fit_ids = payload.get("policy_fit_patient_ids")
    if not isinstance(fit_ids, list) or len(fit_ids) != EXPECTED_PARENT_FIT_COUNT:
        raise ValueError("parent manifest must contain exactly 930 fit-side IDs")
    normalized = {str(value) for value in fit_ids}
    if len(normalized) != EXPECTED_PARENT_FIT_COUNT:
        raise ValueError("parent fit-side IDs must be unique")
    return normalized


def build_manifest(
    fit_rows: Sequence[Mapping[str, object]],
    calibration_rows: Sequence[Mapping[str, object]],
    *,
    source_sha256: str,
    parent_manifest_sha256: str,
    stats_sha256: str,
) -> dict[str, object]:
    fit_ids = [_patient_id(row) for row in fit_rows]
    calibration_ids = [_patient_id(row) for row in calibration_rows]
    return {
        "schema_version": 1,
        "experiment_id": "E07",
        "status": "candidate_split_not_model_run_authorization",
        "source_scope": "paper_fit_side_only",
        "source_sha256": source_sha256,
        "parent_split_manifest_sha256": parent_manifest_sha256,
        "parent_policy_fit_count": EXPECTED_PARENT_FIT_COUNT,
        "parent_fit_is_disjoint_from_development_and_internal_holdout": True,
        "selection": {
            "method": "sha256_rank_within_four_class_label",
            "salt": SPLIT_SALT,
            "labels": list(FOUR_CLASS_LABELS),
            "calibration_per_class": CALIBRATION_PER_CLASS,
        },
        "e07_policy_fit_count": len(fit_rows),
        "e07_calibration_count": len(calibration_rows),
        "fit_calibration_overlap": 0,
        "e07_policy_fit_label_counts": dict(sorted(Counter(
            str(row["four_class_label"]) for row in fit_rows
        ).items())),
        "e07_calibration_label_counts": dict(sorted(Counter(
            str(row["four_class_label"]) for row in calibration_rows
        ).items())),
        "e07_policy_fit_patient_ids": sorted(fit_ids),
        "e07_calibration_patient_ids": sorted(calibration_ids),
        "e07_policy_fit_ids_sha256": _ids_sha256(fit_ids),
        "e07_calibration_ids_sha256": _ids_sha256(calibration_ids),
        "policy_stats_e07_fit830_candidate_sha256": stats_sha256,
        "calibration_cases_materialized": False,
        "numeric_thresholds_frozen": False,
        "diagnostic_noninferiority_margin_frozen": False,
        "formal_preregistration_complete": False,
        "formal_model_run_authorized": False,
        "benchmark_dialogue_run": False,
        "internal_holdout_case_file_read": False,
        "internal_holdout_used": False,
        "official_test_used": False,
        "usage_rule": (
            "This candidate may be reviewed or replaced before model output. "
            "Once authorized and used for threshold selection, its IDs, fit statistics, "
            "candidate grid, endpoints, and failure policy must not change based on "
            "calibration or holdout results."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--parent-manifest", type=Path, default=PARENT_MANIFEST)
    parser.add_argument("--output-manifest", type=Path, default=OUTPUT_MANIFEST)
    parser.add_argument("--output-stats", type=Path, default=OUTPUT_STATS)
    args = parser.parse_args()

    source_sha256 = sha256_path(args.source)
    parent_sha256 = sha256_path(args.parent_manifest)
    if source_sha256 != EXPECTED_SOURCE_SHA256:
        raise ValueError("source hash differs from the frozen validation source")
    if parent_sha256 != EXPECTED_PARENT_MANIFEST_SHA256:
        raise ValueError("parent split manifest hash differs from the frozen version")

    parent = json.loads(args.parent_manifest.read_text(encoding="utf-8"))
    eligible_ids = validate_parent_manifest(parent)
    samples = json.loads(args.source.read_text(encoding="utf-8"))
    if not isinstance(samples, list):
        raise ValueError("source must be a JSON list")
    fit_rows, calibration_rows = build_candidate_split(samples, eligible_ids)

    if len(fit_rows) != 830 or len(calibration_rows) != 100:
        raise AssertionError("frozen E07 candidate must be 830 fit + 100 calibration")
    stats = fit_statistics(fit_rows)
    args.output_stats.write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    manifest = build_manifest(
        fit_rows,
        calibration_rows,
        source_sha256=source_sha256,
        parent_manifest_sha256=parent_sha256,
        stats_sha256=sha256_path(args.output_stats),
    )
    args.output_manifest.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "status": manifest["status"],
        "e07_policy_fit_count": manifest["e07_policy_fit_count"],
        "e07_calibration_count": manifest["e07_calibration_count"],
        "e07_policy_fit_label_counts": manifest["e07_policy_fit_label_counts"],
        "e07_calibration_label_counts": manifest["e07_calibration_label_counts"],
        "calibration_cases_materialized": manifest["calibration_cases_materialized"],
        "formal_model_run_authorized": manifest["formal_model_run_authorized"],
        "internal_holdout_used": manifest["internal_holdout_used"],
        "official_test_used": manifest["official_test_used"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
