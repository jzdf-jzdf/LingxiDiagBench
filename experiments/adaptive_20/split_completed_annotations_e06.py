#!/usr/bin/env python3
"""Custodian-only split of completed E06 forms into release and locked files."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.adaptive_20.prepare_annotation_pack_e06 import RATER_FIELDS
from experiments.adaptive_20.score_annotations_e06 import load_form


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_key(path, expected_split):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("experiment_id") != "E06":
        raise ValueError("key must declare E06")
    if payload.get("split") != expected_split:
        raise ValueError(f"expected {expected_split} key")
    rows = payload.get("items") or []
    indexed = {row["blind_id"]: row for row in rows}
    if not rows or len(indexed) != len(rows):
        raise ValueError("key blind IDs must be unique and non-empty")
    return payload, indexed


def split_completed_forms(calibration_key, validation_key, rater_a, rater_b):
    calibration_ids = set(calibration_key)
    validation_ids = set(validation_key)
    if calibration_ids & validation_ids:
        raise ValueError("calibration and validation blind IDs overlap")
    expected = calibration_ids | validation_ids
    if set(rater_a) != expected or set(rater_b) != expected:
        raise ValueError("completed forms must exactly match the union of both keys")
    calibration_contexts = {
        row["context_id"] for row in calibration_key.values()
    }
    validation_contexts = {
        row["context_id"] for row in validation_key.values()
    }
    if calibration_contexts & validation_contexts:
        raise ValueError("context leakage across calibration and validation keys")

    def selected(form, ids):
        return [form[blind_id] for blind_id in sorted(ids)]

    return {
        "calibration": {
            "A": selected(rater_a, calibration_ids),
            "B": selected(rater_b, calibration_ids),
        },
        "locked_validation": {
            "A": selected(rater_a, validation_ids),
            "B": selected(rater_b, validation_ids),
        },
        "context_counts": {
            "calibration": len(calibration_contexts),
            "locked_validation": len(validation_contexts),
        },
    }


def write_form(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RATER_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_split_directory(path, split, forms, context_count, custody):
    path.mkdir(parents=True, exist_ok=False)
    artifacts = {}
    for rater_id in ("A", "B"):
        form_path = path / f"rater_{rater_id}_{split}.csv"
        write_form(form_path, forms[rater_id])
        artifacts[form_path.name] = {
            "rows": len(forms[rater_id]),
            "bytes": form_path.stat().st_size,
            "sha256": sha256_file(form_path),
        }
    manifest = {
        "experiment_id": "E06",
        "split": split,
        "custody": custody,
        "context_count": context_count,
        "artifacts": artifacts,
        "contains_labels": True,
        "labels_printed_to_stdout": False,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    manifest_path = path / "split_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def ensure_separate_directories(calibration_dir, validation_dir):
    calibration_dir = calibration_dir.resolve()
    validation_dir = validation_dir.resolve()
    if calibration_dir == validation_dir:
        raise ValueError("calibration and validation directories must differ")
    if calibration_dir in validation_dir.parents or validation_dir in calibration_dir.parents:
        raise ValueError("calibration and validation directories must not be nested")
    return calibration_dir, validation_dir


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--calibration-key", required=True)
    parser.add_argument("--validation-key", required=True)
    parser.add_argument("--rater-a", required=True)
    parser.add_argument("--rater-b", required=True)
    parser.add_argument("--calibration-output-dir", required=True)
    parser.add_argument("--validation-custody-dir", required=True)
    args = parser.parse_args()

    _, calibration_key = load_key(args.calibration_key, "calibration")
    _, validation_key = load_key(args.validation_key, "locked_validation")
    result = split_completed_forms(
        calibration_key,
        validation_key,
        load_form(args.rater_a),
        load_form(args.rater_b),
    )
    calibration_dir, validation_dir = ensure_separate_directories(
        Path(args.calibration_output_dir),
        Path(args.validation_custody_dir),
    )
    calibration_manifest = write_split_directory(
        calibration_dir,
        "calibration",
        result["calibration"],
        result["context_counts"]["calibration"],
        "release_to_researcher",
    )
    validation_manifest = write_split_directory(
        validation_dir,
        "locked_validation",
        result["locked_validation"],
        result["context_counts"]["locked_validation"],
        "retain_by_independent_custodian_until_release",
    )
    print(json.dumps({
        "experiment_id": "E06",
        "calibration_rows_per_rater": next(iter(
            item["rows"] for item in calibration_manifest["artifacts"].values()
        )),
        "locked_validation_rows_per_rater": next(iter(
            item["rows"] for item in validation_manifest["artifacts"].values()
        )),
        "calibration_manifest_sha256": sha256_file(
            calibration_dir / "split_manifest.json"
        ),
        "validation_manifest_sha256": sha256_file(
            validation_dir / "split_manifest.json"
        ),
        "labels_printed_to_stdout": False,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
