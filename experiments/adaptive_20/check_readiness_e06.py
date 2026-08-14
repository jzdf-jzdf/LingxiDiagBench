#!/usr/bin/env python3
"""Fail-closed governance readiness check for E06 surface generation."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


SCHEMA_VERSION = "E06-readiness-v1"
VALIDATION_MODES = {"locked_validation", "one_shot"}
SHA256_RE = re.compile(r"[0-9a-f]{64}")
COMMIT_RE = re.compile(r"[0-9a-f]{7,40}")
PLACEHOLDERS = {"", "none", "null", "pending", "tbd", "todo", "unit-test-only"}

REQUIRED_TRUE = (
    "two_independent_raters_confirmed",
    "rater_background_form_frozen",
    "ethics_or_irb_applicability_determined",
    "content_warning_approved",
    "voluntary_pause_withdrawal_procedure_frozen",
    "debrief_support_route_frozen",
    "compensation_time_frozen",
    "missing_data_policy_frozen",
    "exclusion_rules_frozen_prelabel",
    "adjudicator_confirmed",
    "contexts_frozen",
    "generation_mechanism_frozen",
    "calibration_policy_frozen",
    "formal_protocol_preregistered",
    "surface_generation_authorized",
    "human_annotation_authorized",
)
OPAQUE_RECORD_FIELDS = (
    "ethics_or_irb_determination_id",
    "rater_a_record_id",
    "rater_b_record_id",
    "adjudicator_record_id",
)
HASH_FIELDS = (
    "rater_materials_sha256",
    "context_source_sha256",
    "generation_config_sha256",
)


def _usable_record(value):
    return isinstance(value, str) and value.strip().lower() not in PLACEHOLDERS


def evaluate_readiness(payload):
    """Return a deterministic readiness report; never grant clinical authority."""
    unmet = []
    if not isinstance(payload, dict):
        return {
            "experiment_id": "E06",
            "ready": False,
            "unmet_count": 1,
            "unmet": ["readiness payload must be an object"],
            "clinical_claims_authorized": False,
        }
    if payload.get("experiment_id") != "E06":
        unmet.append("experiment_id must be E06")
    if payload.get("schema_version") != SCHEMA_VERSION:
        unmet.append(f"schema_version must be {SCHEMA_VERSION}")
    if payload.get("status") != "ready_for_surface_generation_and_recruitment":
        unmet.append("status is not ready_for_surface_generation_and_recruitment")

    for field in REQUIRED_TRUE:
        if payload.get(field) is not True:
            unmet.append(f"{field} must be true")
    for field in OPAQUE_RECORD_FIELDS:
        if not _usable_record(payload.get(field)):
            unmet.append(f"{field} must be a non-placeholder opaque record ID")
    if (
        _usable_record(payload.get("rater_a_record_id"))
        and _usable_record(payload.get("rater_b_record_id"))
        and payload["rater_a_record_id"] == payload["rater_b_record_id"]
    ):
        unmet.append("rater record IDs must differ")
    for field in HASH_FIELDS:
        value = payload.get(field)
        if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
            unmet.append(f"{field} must be a lowercase SHA-256 digest")
    commit = payload.get("formal_protocol_git_commit")
    if not isinstance(commit, str) or COMMIT_RE.fullmatch(commit) is None:
        unmet.append("formal_protocol_git_commit must be a 7-40 character hex commit")

    mode = payload.get("validation_mode")
    if mode not in VALIDATION_MODES:
        unmet.append("validation_mode must be locked_validation or one_shot")
    elif mode == "locked_validation":
        if payload.get("independent_custodian_confirmed") is not True:
            unmet.append("locked_validation requires an independent custodian")
        if not _usable_record(payload.get("custodian_record_id")):
            unmet.append("locked_validation requires a custodian record ID")
        if payload.get("separate_validation_custody_confirmed") is not True:
            unmet.append("locked_validation requires separate label custody")
    elif mode == "one_shot":
        if payload.get("one_shot_no_revision_commitment") is not True:
            unmet.append("one_shot requires a no-within-corpus-revision commitment")

    for field in ("benchmark_data_used", "internal_holdout_used", "test_split_used"):
        if payload.get(field) is not False:
            unmet.append(f"{field} must be false")
    if payload.get("clinical_adequacy_evaluated") is not False:
        unmet.append("clinical_adequacy_evaluated must be false")
    if payload.get("clinical_claims_authorized") is not False:
        unmet.append("clinical_claims_authorized must be false")

    return {
        "experiment_id": "E06",
        "schema_version": SCHEMA_VERSION,
        "validation_mode": mode,
        "ready": not unmet,
        "unmet_count": len(unmet),
        "unmet": unmet,
        "clinical_claims_authorized": False,
    }


def assert_ready_for_generation(payload):
    report = evaluate_readiness(payload)
    if not report["ready"]:
        raise ValueError("E06 readiness gate failed: " + "; ".join(report["unmet"]))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--readiness", required=True)
    args = parser.parse_args()
    payload = json.loads(Path(args.readiness).read_text(encoding="utf-8"))
    report = evaluate_readiness(payload)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ready"] else 2)


if __name__ == "__main__":
    main()
