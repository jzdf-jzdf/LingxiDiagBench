#!/usr/bin/env python3
"""Materialize the frozen E07 calibration rows only after explicit authorization.

The source is the already frozen validation file, restricted to the 100 IDs in
the committed candidate manifest.  This tool never reads the internal holdout
or official test split and never starts a model.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Mapping, Sequence


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.adaptive_20.run_runtime_smoke_e07 import (
    AUTHORIZATION_SCOPE,
    EXPECTED_CANDIDATE_SHA256,
    EXPECTED_RUNTIME_CONFIG_SHA256,
    EXPECTED_SMOKE_CASE_ID,
    FOUR_CLASS_LABELS,
    select_smoke_case_id,
    sha256_path,
    validate_calibration_rows,
)


EXPERIMENT_ROOT = PROJECT_ROOT / "experiments" / "adaptive_20"
SOURCE = PROJECT_ROOT / "raw_data" / "LingxiDiag-16K_validation_data.json"
CANDIDATE_MANIFEST = EXPERIMENT_ROOT / "E07_calibration_split_candidate.json"
RUNTIME_CONFIG = EXPERIMENT_ROOT / "E07_runtime_adapter_draft.json"
EXPECTED_SOURCE_SHA256 = (
    "cb83204cccb6471f1239a83af463d5f6feb5743820d9af050a0194cbaa566cc0"
)
MATERIALIZATION_STATUS = "authorized_calibration_materialization"


def _load_mapping(path: Path, *, source: str) -> Mapping[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError(f"{source} must be a JSON object")
    return payload


def _resolve_under(path: Path, parent: Path, *, source: str) -> Path:
    resolved = path if path.is_absolute() else PROJECT_ROOT / path
    resolved = resolved.resolve()
    try:
        resolved.relative_to(parent.resolve())
    except ValueError as exc:
        raise ValueError(f"{source} must remain under {parent}") from exc
    return resolved


def validate_materialization_authorization(
    payload: Mapping[str, object],
) -> None:
    required = {
        "schema_version": 1,
        "experiment_id": "E07",
        "status": MATERIALIZATION_STATUS,
        "authorized": True,
        "authorization_source": "explicit_user_confirmation",
        "authorization_scope": AUTHORIZATION_SCOPE,
        "candidate_manifest_sha256": EXPECTED_CANDIDATE_SHA256,
        "runtime_config_sha256": EXPECTED_RUNTIME_CONFIG_SHA256,
        "materialization_authorized": True,
        "one_case_smoke_authorized": True,
        "smoke_case_id": EXPECTED_SMOKE_CASE_ID,
        "threshold_selection_authorized": False,
        "internal_holdout_used": False,
        "official_test_used": False,
    }
    for key, expected in required.items():
        if payload.get(key) != expected:
            raise ValueError(f"materialization authorization field {key} mismatch")
    for key in ("authorized_by", "authorized_at", "materialized_calibration_file"):
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"materialization authorization field {key} is empty")


def build_materialized_rows(
    source_rows: object,
    calibration_ids: Sequence[str],
) -> list[Mapping[str, object]]:
    if not isinstance(source_rows, list):
        raise ValueError("frozen validation source must be a JSON list")
    by_id: dict[str, Mapping[str, object]] = {}
    for row in source_rows:
        if not isinstance(row, Mapping):
            raise ValueError("every source row must be an object")
        patient_id = str(row.get("patient_id", ""))
        if not patient_id:
            raise ValueError("every source row must contain patient_id")
        if patient_id in by_id:
            raise ValueError(f"duplicate source patient_id: {patient_id}")
        by_id[patient_id] = row
    normalized_ids = [str(value) for value in calibration_ids]
    if len(normalized_ids) != 100 or len(set(normalized_ids)) != 100:
        raise ValueError("candidate calibration IDs must be exactly 100 unique IDs")
    missing = set(normalized_ids).difference(by_id)
    if missing:
        raise ValueError(f"candidate calibration IDs missing from source: {len(missing)}")
    rows = [by_id[patient_id] for patient_id in normalized_ids]
    validate_calibration_rows(
        rows,
        expected_ids=normalized_ids,
        smoke_case_id=EXPECTED_SMOKE_CASE_ID,
    )
    return rows


def materialize(
    *,
    authorization_path: Path,
    output_path: Path,
    manifest_path: Path,
) -> Mapping[str, object]:
    authorization = _load_mapping(
        authorization_path, source="materialization authorization"
    )
    # Authorization is checked before opening the source case file.
    validate_materialization_authorization(authorization)
    authorized_output = _resolve_under(
        Path(str(authorization["materialized_calibration_file"])),
        PROJECT_ROOT / "raw_data",
        source="authorized materialized calibration",
    )
    output_path = _resolve_under(
        output_path, PROJECT_ROOT / "raw_data", source="materialized calibration"
    )
    if output_path != authorized_output:
        raise ValueError("output path differs from the explicit authorization")
    manifest_path = _resolve_under(
        manifest_path,
        PROJECT_ROOT / "evaluation_results" / "adaptive_20",
        source="materialization manifest",
    )
    if output_path.exists() or manifest_path.exists():
        raise FileExistsError("materialization outputs already exist; refusing overwrite")
    if sha256_path(CANDIDATE_MANIFEST) != EXPECTED_CANDIDATE_SHA256:
        raise ValueError("candidate manifest SHA-256 mismatch")
    if sha256_path(RUNTIME_CONFIG) != EXPECTED_RUNTIME_CONFIG_SHA256:
        raise ValueError("runtime config SHA-256 mismatch")
    if sha256_path(SOURCE) != EXPECTED_SOURCE_SHA256:
        raise ValueError("frozen validation source SHA-256 mismatch")

    candidate = _load_mapping(CANDIDATE_MANIFEST, source="candidate manifest")
    calibration_ids = candidate.get("e07_calibration_patient_ids")
    if not isinstance(calibration_ids, list):
        raise ValueError("candidate manifest calibration IDs are missing")
    normalized_ids = [str(value) for value in calibration_ids]
    if select_smoke_case_id(normalized_ids) != EXPECTED_SMOKE_CASE_ID:
        raise ValueError("deterministic smoke-case selection changed")
    source_rows = json.loads(SOURCE.read_text(encoding="utf-8"))
    rows = build_materialized_rows(source_rows, calibration_ids)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(rows, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    output_sha256 = sha256_path(output_path)
    counts = Counter(str(row["four_class_label"]) for row in rows)
    manifest = {
        "schema_version": 1,
        "experiment_id": "E07",
        "artifact": "authorized_calibration100_materialization",
        "authorization_sha256": sha256_path(authorization_path),
        "source_sha256": EXPECTED_SOURCE_SHA256,
        "candidate_manifest_sha256": EXPECTED_CANDIDATE_SHA256,
        "runtime_config_sha256": EXPECTED_RUNTIME_CONFIG_SHA256,
        "materialized_calibration_file": str(output_path),
        "materialized_calibration_sha256": output_sha256,
        "calibration_count": len(rows),
        "label_counts": {label: counts[label] for label in FOUR_CLASS_LABELS},
        "smoke_case_id_frozen_before_materialization": EXPECTED_SMOKE_CASE_ID,
        "model_called": False,
        "threshold_selected": False,
        "internal_holdout_used": False,
        "official_test_used": False,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    manifest = materialize(
        authorization_path=args.authorization,
        output_path=args.output,
        manifest_path=args.manifest,
    )
    print(json.dumps(manifest, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
