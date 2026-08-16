#!/usr/bin/env python3
"""Authorized one-case E07 runtime smoke collector.

This command refuses to read a materialized calibration file unless a separate
authorization artifact matches the frozen candidate and runtime configuration.
It never selects a stopping threshold.  Model lifecycle is owned by
``run_e07_runtime_smoke.sh`` so every exit path can stop vLLM.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Mapping, Sequence


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

EXPERIMENT_ROOT = PROJECT_ROOT / "experiments" / "adaptive_20"
CANDIDATE_MANIFEST = EXPERIMENT_ROOT / "E07_calibration_split_candidate.json"
RUNTIME_CONFIG = EXPERIMENT_ROOT / "E07_runtime_adapter_draft.json"
EXPECTED_CANDIDATE_SHA256 = (
    "48a43fcbe9bf6c571a02c6ca6b96d9571121aa937afec4885f1e048cd8459215"
)
EXPECTED_RUNTIME_CONFIG_SHA256 = (
    "1bf68fd9f210c3f3ea2d9c270de67b0592c026e9bce4b1c032d15623cac4bc2e"
)
EXPECTED_ADAPTER_SHA256 = (
    "1f1297f0d08aa381e40060352b5f16e85ab5de42817f0307763d66469b5475b5"
)
EXPECTED_STATS_SHA256 = (
    "c320c3923c8c44054c75076b8f0e75e0bb154c1f8177b57b43aad9cc15c050d5"
)
FOUR_CLASS_LABELS = ("Anxiety", "Depression", "Mixed", "Others")
EXPECTED_CALIBRATION_COUNT = 100
EXPECTED_PER_CLASS = 25
EXPECTED_REPEATS = 2
SMOKE_CASE_SALT = "lingxi-e07-runtime-smoke-v1"
EXPECTED_SMOKE_CASE_ID = "372137789"
AUTHORIZATION_SCOPE = "materialize_calibration100_and_run_one_case_smoke_only"
MODEL_SPEC = "Qwen3-8B@127.0.0.1:9060"


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_mapping(path: Path, *, source: str) -> Mapping[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError(f"{source} must be a JSON object")
    return payload


def _path_under(path: Path, parent: Path, *, source: str) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(parent.resolve())
    except ValueError as exc:
        raise ValueError(f"{source} must remain under {parent}") from exc
    return resolved


def validate_authorization(
    authorization: Mapping[str, object],
    *,
    candidate_manifest_sha256: str,
    runtime_config_sha256: str,
) -> None:
    required_exact = {
        "schema_version": 1,
        "experiment_id": "E07",
        "status": "authorized_one_case_runtime_smoke",
        "authorized": True,
        "authorization_scope": AUTHORIZATION_SCOPE,
        "candidate_manifest_sha256": candidate_manifest_sha256,
        "runtime_config_sha256": runtime_config_sha256,
        "model_smoke_repeats": EXPECTED_REPEATS,
        "smoke_case_id": EXPECTED_SMOKE_CASE_ID,
        "calibration_cases_materialized": True,
        "threshold_selection_authorized": False,
        "internal_holdout_used": False,
        "official_test_used": False,
    }
    for key, expected in required_exact.items():
        if authorization.get(key) != expected:
            raise ValueError(f"authorization field {key} is not the frozen value")
    for key in (
        "authorized_by", "authorized_at", "authorization_source",
        "materialized_calibration_file",
        "materialized_calibration_sha256",
    ):
        value = authorization.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"authorization field {key} must be nonempty")
    if authorization["authorization_source"] != "explicit_user_confirmation":
        raise ValueError("authorization must derive from explicit user confirmation")
    digest = str(authorization["materialized_calibration_sha256"])
    if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
        raise ValueError("materialized calibration SHA-256 is invalid")


def select_smoke_case_id(patient_ids: Sequence[str]) -> str:
    if not patient_ids or len(set(patient_ids)) != len(patient_ids):
        raise ValueError("smoke selection requires unique nonempty patient IDs")
    return min(
        patient_ids,
        key=lambda patient_id: (
            hashlib.sha256(
                f"{SMOKE_CASE_SALT}\0{patient_id}".encode("utf-8")
            ).hexdigest(),
            patient_id,
        ),
    )


def validate_calibration_rows(
    rows: object,
    *,
    expected_ids: Sequence[str],
    smoke_case_id: str,
) -> Mapping[str, object]:
    if not isinstance(rows, list) or len(rows) != EXPECTED_CALIBRATION_COUNT:
        raise ValueError("materialized calibration must contain exactly 100 rows")
    by_id: dict[str, Mapping[str, object]] = {}
    counts: Counter[str] = Counter()
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("every materialized calibration row must be an object")
        patient_id = str(row.get("patient_id", ""))
        if not patient_id:
            raise ValueError("every materialized calibration row needs patient_id")
        if patient_id in by_id:
            raise ValueError(f"duplicate materialized patient_id: {patient_id}")
        label = row.get("four_class_label")
        if label not in FOUR_CLASS_LABELS:
            raise ValueError(f"unexpected four_class_label: {label!r}")
        by_id[patient_id] = row
        counts[str(label)] += 1
    if set(by_id) != {str(value) for value in expected_ids}:
        raise ValueError("materialized IDs differ from the frozen calibration IDs")
    if counts != Counter({label: EXPECTED_PER_CLASS for label in FOUR_CLASS_LABELS}):
        raise ValueError("materialized calibration is not 25-per-class balanced")
    if smoke_case_id not in by_id:
        raise ValueError("authorized smoke_case_id is absent from calibration")
    return by_id[smoke_case_id]


def load_authorized_smoke_case(
    authorization_path: Path,
) -> tuple[Mapping[str, object], Mapping[str, object], Path]:
    if sha256_path(CANDIDATE_MANIFEST) != EXPECTED_CANDIDATE_SHA256:
        raise ValueError("candidate manifest SHA-256 mismatch")
    if sha256_path(RUNTIME_CONFIG) != EXPECTED_RUNTIME_CONFIG_SHA256:
        raise ValueError("runtime config SHA-256 mismatch")
    candidate = _load_mapping(CANDIDATE_MANIFEST, source="candidate manifest")
    runtime = _load_mapping(RUNTIME_CONFIG, source="runtime config")
    implementation = runtime.get("implementation")
    if not isinstance(implementation, Mapping):
        raise ValueError("runtime config implementation block is missing")
    if implementation.get("adapter_sha256") != EXPECTED_ADAPTER_SHA256:
        raise ValueError("runtime config adapter SHA-256 mismatch")
    doctor_config = runtime.get("components", {}).get("doctor", {})
    if doctor_config.get("fit_statistics_file_sha256") != EXPECTED_STATS_SHA256:
        raise ValueError("runtime config statistics SHA-256 mismatch")
    if runtime.get("runtime_frozen") is not False:
        raise ValueError("runtime smoke must precede runtime freezing")

    authorization = _load_mapping(authorization_path, source="authorization")
    validate_authorization(
        authorization,
        candidate_manifest_sha256=EXPECTED_CANDIDATE_SHA256,
        runtime_config_sha256=EXPECTED_RUNTIME_CONFIG_SHA256,
    )
    raw_path = Path(str(authorization["materialized_calibration_file"]))
    if not raw_path.is_absolute():
        raw_path = PROJECT_ROOT / raw_path
    calibration_path = _path_under(
        raw_path, PROJECT_ROOT / "raw_data", source="materialized calibration"
    )
    if not calibration_path.is_file():
        raise ValueError("materialized calibration file is missing")
    if sha256_path(calibration_path) != authorization["materialized_calibration_sha256"]:
        raise ValueError("materialized calibration SHA-256 mismatch")
    rows = json.loads(calibration_path.read_text(encoding="utf-8"))
    expected_ids = candidate.get("e07_calibration_patient_ids")
    if not isinstance(expected_ids, list) or len(expected_ids) != 100:
        raise ValueError("candidate manifest lacks exactly 100 calibration IDs")
    normalized_ids = [str(value) for value in expected_ids]
    if select_smoke_case_id(normalized_ids) != EXPECTED_SMOKE_CASE_ID:
        raise ValueError("frozen deterministic smoke-case selection changed")
    sample = validate_calibration_rows(
        rows,
        expected_ids=normalized_ids,
        smoke_case_id=str(authorization["smoke_case_id"]),
    )
    return authorization, sample, calibration_path


def _write_json_exclusive(path: Path, payload: Mapping[str, object]) -> None:
    path = _path_under(
        path, PROJECT_ROOT / "evaluation_results" / "adaptive_20",
        source="smoke output",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def collect_smoke(
    *,
    authorization_path: Path,
    repeat: int,
    output: Path,
    model_spec: str = MODEL_SPEC,
) -> Mapping[str, object]:
    if repeat not in (1, 2):
        raise ValueError("runtime smoke repeat must be 1 or 2")
    if model_spec != MODEL_SPEC:
        raise ValueError("runtime smoke model endpoint is not frozen")
    authorization, sample, calibration_path = load_authorized_smoke_case(
        authorization_path
    )

    os.environ["ADAPTIVE_POLICY_STATS"] = str(
        EXPERIMENT_ROOT / "policy_stats_e07_fit830_candidate.json"
    )
    os.environ["RISK_SCREEN_DEADLINE"] = "2"
    os.environ["EXPERIMENT_SEED"] = "20260812"

    # Import order is part of the deterministic Verifier contract.
    import experiments.adaptive_20.run_eval_repro_greedy  # noqa: F401
    from evaluation.unified_doctor_eval import DiagnosisVerifier
    from experiments.adaptive_20.collect_prefix_trajectories_e07 import (
        collect_case_trajectory,
    )
    from experiments.adaptive_20.runtime_adapters_e07 import (
        AdaptiveDoctorE07Adapter,
        DeterministicPatientE07Adapter,
        FrozenVerifierE07Adapter,
    )
    from src.doctor.doctor_adaptive_risk_clarify_e04b import Doctor
    from src.patient.patient_v3det import Patient

    doctor = Doctor(sample, "", "", model_spec, True)
    patient = Patient(sample, model_spec, True)
    verifier = DiagnosisVerifier(model_spec, max_workers=1)
    doctor_adapter = AdaptiveDoctorE07Adapter(
        doctor,
        stats_path=EXPERIMENT_ROOT / "policy_stats_e07_fit830_candidate.json",
    )
    patient_adapter = DeterministicPatientE07Adapter(patient)
    verifier_adapter = FrozenVerifierE07Adapter(verifier)
    trajectory = collect_case_trajectory(
        case_id=str(sample["patient_id"]),
        truth_4class=str(sample["four_class_label"]),
        select_after_observation=doctor_adapter.select_after_observation,
        render_question=doctor_adapter.render_question,
        answer_question=patient_adapter.answer_question,
        verify_prefix=verifier_adapter.verify_prefix,
        is_ordinary_topic=doctor_adapter.is_ordinary_topic,
    ).to_dict()
    payload = {
        "schema_version": 1,
        "experiment_id": "E07",
        "run_type": "one_case_runtime_smoke_not_threshold_selection",
        "repeat": repeat,
        "case_id": str(sample["patient_id"]),
        "authorization_sha256": sha256_path(authorization_path),
        "candidate_manifest_sha256": EXPECTED_CANDIDATE_SHA256,
        "runtime_config_sha256": EXPECTED_RUNTIME_CONFIG_SHA256,
        "materialized_calibration_sha256": sha256_path(calibration_path),
        "threshold_selection_authorized": False,
        "internal_holdout_used": False,
        "official_test_used": False,
        "trajectory": trajectory,
    }
    _write_json_exclusive(output, payload)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--repeat", type=int, choices=(1, 2))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--model", default=MODEL_SPEC)
    args = parser.parse_args()
    authorization, sample, calibration_path = load_authorized_smoke_case(
        args.authorization
    )
    if args.validate_only:
        print(json.dumps({
            "authorization_valid": True,
            "case_id": str(sample["patient_id"]),
            "calibration_count": EXPECTED_CALIBRATION_COUNT,
            "calibration_sha256": sha256_path(calibration_path),
            "model_smoke_repeats": authorization["model_smoke_repeats"],
            "threshold_selection_authorized": False,
            "internal_holdout_used": False,
            "official_test_used": False,
        }, ensure_ascii=False, sort_keys=True))
        return
    if args.repeat is None or args.output is None:
        parser.error("--repeat and --output are required unless --validate-only is used")
    collect_smoke(
        authorization_path=args.authorization,
        repeat=args.repeat,
        output=args.output,
        model_spec=args.model,
    )


if __name__ == "__main__":
    main()
