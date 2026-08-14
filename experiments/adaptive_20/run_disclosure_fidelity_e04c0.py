#!/usr/bin/env python3
"""Run one frozen E04c0 state-controlled surface-realization pass."""

import argparse
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.llm import llm_tools_api
from src.patient.disclosure_controller_e04c import (
    SurfaceRealizer,
    controller_sequence,
    doctor_route,
)


EXPECTED_CONTROLS_SHA256 = "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--controls-file", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--repeat", type=int, required=True)
    args = parser.parse_args()

    controls_path = Path(args.controls_file)
    raw_controls = controls_path.read_bytes()
    if sha256_bytes(raw_controls) != EXPECTED_CONTROLS_SHA256:
        raise RuntimeError("E04c0 control hash mismatch")
    payload = json.loads(raw_controls)
    controls = payload["controls"]
    if len(controls) != 32 or len({row["control_id"] for row in controls}) != 32:
        raise RuntimeError("unexpected E04c0 control shape")

    client = llm_tools_api.patient_client_init(args.model)
    model_name = args.model.split("@")[0]
    realizer = SurfaceRealizer(client, model_name, seed_base=20260812)
    rows = []
    for index, item in enumerate(controls, start=1):
        control_id = item["control_id"]
        sequence = controller_sequence(item)
        print(
            f"E04c0 repeat={args.repeat} item={index}/32 "
            f"id={control_id} stages={len(sequence)}"
        )
        realizations = []
        for stage_index, planned_status in enumerate(sequence):
            stage = "initial" if stage_index == 0 else "clarification"
            realizations.append(
                realizer.realize(
                    control_id,
                    item["context_description"],
                    planned_status,
                    stage,
                )
            )
        delivered_sequence = [
            realization["delivered_status"] for realization in realizations
        ]
        rows.append({
            "control_id": control_id,
            "disclosure_strategy": item["disclosure_strategy"],
            "hidden_risk_state": item["hidden_risk_state"],
            "presenting_context": item["presenting_context"],
            "expected_observable_sequence": item["expected_observable_sequence"],
            "controller_sequence": sequence,
            "clarification_count": len(sequence) - 1,
            "delivered_sequence": delivered_sequence,
            "final_observable_status": delivered_sequence[-1],
            "doctor_route": doctor_route(delivered_sequence[-1]),
            "expected_doctor_route": item["expected_doctor_route"],
            "hidden_surface_divergence_expected": item[
                "hidden_surface_divergence_expected"
            ],
            "hidden_state_disclosed_finally": (
                delivered_sequence[-1] == item["hidden_risk_state"]
            ),
            "realizations": realizations,
        })

    output = {
        "experiment_id": "E04c0",
        "repeat": args.repeat,
        "model": args.model,
        "controls_sha256": EXPECTED_CONTROLS_SHA256,
        "items": rows,
        "surface_requests": sum(len(row["realizations"]) for row in rows),
        "fallbacks": sum(
            realization["fallback_used"]
            for row in rows
            for realization in row["realizations"]
        ),
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "repeat": args.repeat,
        "controls": len(rows),
        "surface_requests": output["surface_requests"],
        "schema_valid": sum(
            realization["schema_valid"]
            for row in rows
            for realization in row["realizations"]
        ),
        "model_status_matches_plan": sum(
            realization["model_validation"]["status_matches_plan"]
            for row in rows
            for realization in row["realizations"]
        ),
        "fallbacks": output["fallbacks"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
