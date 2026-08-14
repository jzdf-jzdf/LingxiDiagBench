#!/usr/bin/env python3
"""Run one frozen E04d2 bounded-selector integration repeat."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.adaptive_20.run_hybrid_adapter_e04d1 import (
    forbidden_prompt_findings,
    run_trajectory,
    synthetic_statistics,
)
from src.llm import llm_tools_api
from src.patient.bounded_surface_selector_e04d2 import (
    BoundedHybridPatientAdapter,
    BoundedSurfaceSelector,
    bounded_surface_index,
)


EXPECTED_HASHES = {
    "controls": "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48",
    "risk_templates": "a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1",
    "bounded_surfaces": "ed780be7fc4ec7d5134d28571d9aaeab8105cfdaa53ea0f20dc4ba2ed659fa47",
    "assignments": "8a1854e3d610f34c3955d5fdfa815c7f0d87e67c51594254472c5fd09f46b3ba",
}


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def assignment_index(payload, controls, contexts):
    assignments = payload.get("assignments") or []
    indexed = {row["control_id"]: row["context_id"] for row in assignments}
    if len(assignments) != 32 or len(indexed) != 32:
        raise RuntimeError("unexpected E04d2 assignment shape")
    if set(indexed) != {row["control_id"] for row in controls}:
        raise RuntimeError("E04d2 assignments do not match frozen controls")
    if not set(indexed.values()).issubset(contexts):
        raise RuntimeError("E04d2 assignment references unknown context")
    if set(Counter(indexed.values()).values()) != {2}:
        raise RuntimeError("each E04d2 context must be assigned twice")
    return indexed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--controls-file", required=True)
    parser.add_argument("--risk-templates-file", required=True)
    parser.add_argument("--bounded-surfaces-file", required=True)
    parser.add_argument("--assignments-file", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--repeat", type=int, required=True)
    args = parser.parse_args()

    paths = {
        "controls": Path(args.controls_file),
        "risk_templates": Path(args.risk_templates_file),
        "bounded_surfaces": Path(args.bounded_surfaces_file),
        "assignments": Path(args.assignments_file),
    }
    raw_inputs = {name: path.read_bytes() for name, path in paths.items()}
    for name, raw in raw_inputs.items():
        if sha256_bytes(raw) != EXPECTED_HASHES[name]:
            raise RuntimeError(f"E04d2 {name} hash mismatch")

    controls = json.loads(raw_inputs["controls"])["controls"]
    risk_templates = json.loads(raw_inputs["risk_templates"])
    bounded_payload = json.loads(raw_inputs["bounded_surfaces"])
    contexts = bounded_surface_index(bounded_payload)
    assignments = assignment_index(
        json.loads(raw_inputs["assignments"]),
        controls,
        contexts,
    )

    client = llm_tools_api.patient_client_init(args.model)
    model_name = args.model.split("@")[0]
    selector = BoundedSurfaceSelector(
        client,
        model_name,
        bounded_payload,
        seed_base=20260814,
    )
    adapter = BoundedHybridPatientAdapter(selector, risk_templates)
    bank_ids = adapter.risk_realizer.bank_ids

    selections = []
    for control in sorted(controls, key=lambda row: row["control_id"]):
        result = adapter.realize_ordinary(
            control["control_id"],
            assignments[control["control_id"]],
        )
        result["forbidden_prompt_findings"] = forbidden_prompt_findings(
            result["prompt"],
            control,
            bank_ids,
        )
        selections.append(result)
    selections_by_id = {row["control_id"]: row for row in selections}
    statistics = synthetic_statistics()
    trajectories = [
        run_trajectory(
            control,
            bank_id,
            selections_by_id[control["control_id"]],
            adapter,
            statistics,
        )
        for control in sorted(controls, key=lambda row: row["control_id"])
        for bank_id in bank_ids
    ]
    payload = {
        "experiment_id": "E04d2",
        "repeat": args.repeat,
        "input_hashes": EXPECTED_HASHES,
        "model": model_name,
        "selector_output_count": len(selections),
        "ordinary_surface_count": sum(
            bool(row["delivered_utterance"]) for row in selections
        ),
        "deterministic_risk_output_count": sum(
            len(row["risk_surfaces"]) for row in trajectories
        ),
        "trajectory_count": len(trajectories),
        "fallback_count": sum(row["fallback_used"] for row in selections),
        "repair_count": sum(row["repair_used"] for row in selections),
        "regeneration_count": sum(row["regeneration_count"] for row in selections),
        "free_ordinary_text_count": sum(
            row["free_ordinary_text_generated"] for row in selections
        ),
        "output_rewrite_count": sum(row["output_rewritten"] for row in selections),
        "hand_selection_count": sum(row["hand_selected"] for row in selections),
        "selector_outputs": selections,
        "trajectories": trajectories,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    Path(args.output).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "repeat": args.repeat,
        "selector_outputs": len(selections),
        "schema_valid": sum(row["schema_valid"] for row in selections),
        "delivered_valid": sum(row["validation"]["valid"] for row in selections),
        "risk_outputs": payload["deterministic_risk_output_count"],
        "trajectories": len(trajectories),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
