#!/usr/bin/env python3
"""Fail-closed repeat and shutdown audit for the E07 one-case runtime smoke."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Mapping


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.adaptive_20.run_runtime_smoke_e07 import (
    EXPECTED_CANDIDATE_SHA256,
    EXPECTED_RUNTIME_CONFIG_SHA256,
)


def _load_mapping(path: Path, *, source: str) -> Mapping[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError(f"{source} must be a JSON object")
    return payload


def analyze_smoke(
    repeat_1: Mapping[str, object],
    repeat_2: Mapping[str, object],
    environment: Mapping[str, object],
) -> dict[str, object]:
    for expected_repeat, payload in ((1, repeat_1), (2, repeat_2)):
        required = {
            "schema_version": 1,
            "experiment_id": "E07",
            "run_type": "one_case_runtime_smoke_not_threshold_selection",
            "repeat": expected_repeat,
            "candidate_manifest_sha256": EXPECTED_CANDIDATE_SHA256,
            "runtime_config_sha256": EXPECTED_RUNTIME_CONFIG_SHA256,
            "threshold_selection_authorized": False,
            "internal_holdout_used": False,
            "official_test_used": False,
        }
        for key, expected in required.items():
            if payload.get(key) != expected:
                raise ValueError(f"repeat {expected_repeat} field {key} mismatch")
        trajectory = payload.get("trajectory")
        if not isinstance(trajectory, Mapping):
            raise ValueError(f"repeat {expected_repeat} trajectory is missing")
        if len(trajectory.get("prefixes", [])) != 6:
            raise ValueError(f"repeat {expected_repeat} must contain six prefixes")
        if not trajectory.get("artifact_sha256_excluding_this_field"):
            raise ValueError(f"repeat {expected_repeat} trajectory hash is missing")

    invariant_fields = (
        "case_id", "authorization_sha256", "candidate_manifest_sha256",
        "runtime_config_sha256", "materialized_calibration_sha256",
    )
    for field in invariant_fields:
        if repeat_1.get(field) != repeat_2.get(field):
            raise ValueError(f"repeat field {field} mismatch")
    first_hash = repeat_1["trajectory"]["artifact_sha256_excluding_this_field"]
    second_hash = repeat_2["trajectory"]["artifact_sha256_excluding_this_field"]
    if first_hash != second_hash:
        raise ValueError("runtime smoke repeat trajectory signatures differ")

    required_environment = {
        "model_started": True,
        "model_stopped": True,
        "port_9060_before": "closed",
        "port_9060_after_shutdown": "closed",
        "gpu0_idle_before": True,
        "gpu0_idle_after_shutdown": True,
    }
    for key, expected in required_environment.items():
        if environment.get(key) != expected:
            raise ValueError(f"environment evidence field {key} mismatch")

    return {
        "schema_version": 1,
        "experiment_id": "E07",
        "gate": "one_case_runtime_smoke",
        "passed": True,
        "case_id": repeat_1["case_id"],
        "repeat_count": 2,
        "trajectory_signature": first_hash,
        "six_prefixes_per_repeat": True,
        "repeat_signature_match": True,
        "model_stopped_before_analysis": True,
        "threshold_selected": False,
        "runtime_frozen_by_this_gate": False,
        "internal_holdout_used": False,
        "official_test_used": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir
    summary = analyze_smoke(
        _load_mapping(output / "repeat_1.json", source="repeat 1"),
        _load_mapping(output / "repeat_2.json", source="repeat 2"),
        _load_mapping(output / "environment_evidence.json", source="environment"),
    )
    destination = output / "smoke_summary.json"
    with destination.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
