#!/usr/bin/env python3
"""Run one frozen E05 four-arm synchronous ablation repeat."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.adaptive_20.run_hybrid_adapter_e04d1 import forbidden_prompt_findings
from src.doctor.risk_ablation_e05 import ARM_IDS, run_ablation_trajectory
from src.llm import llm_tools_api
from src.patient.bounded_surface_selector_e04d2 import (
    BoundedSurfaceSelector,
    bounded_surface_index,
)
from src.patient.deterministic_risk_surface_e04d import DeterministicRiskSurfaceAdapter


EXPECTED_HASHES = {
    "controls": "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48",
    "risk_templates": "a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1",
    "bounded_surfaces": "c924e888ee9babb518a8dc96289884618c5948d2dfbfb282aed90852d123985a",
    "assignments": "ca7888ae69be4fdb8b542cabbb29883871120826b25de4c505b445c9c0e9ac1f",
    "statistics": "6d3839baf2aef45e013c6dfa990115962d729e1374e5ed12ae0bfffa3444213b",
}


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def assignment_index(payload, controls, contexts):
    rows = payload.get("assignments") or []
    indexed = {row["control_id"]: row["context_id"] for row in rows}
    if len(rows) != 32 or len(indexed) != 32:
        raise RuntimeError("unexpected E05 assignment shape")
    if set(indexed) != {row["control_id"] for row in controls}:
        raise RuntimeError("E05 assignments do not match frozen controls")
    if not set(indexed.values()).issubset(contexts):
        raise RuntimeError("E05 assignment references unknown context")
    if set(Counter(indexed.values()).values()) != {2}:
        raise RuntimeError("each E05 context must be assigned twice")
    return indexed


def e05_forbidden_prompt_findings(prompt, control):
    result = forbidden_prompt_findings(prompt, control, ("formal",))
    extra_names = ("arm_id", "observable_plan", "assignment")
    result["field_names_present"].extend(
        name for name in extra_names if name in prompt
    )
    result["field_names_present"] = sorted(set(result["field_names_present"]))
    result["arm_values_present"] = [arm for arm in ARM_IDS if arm in prompt]
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--controls-file", required=True)
    parser.add_argument("--risk-templates-file", required=True)
    parser.add_argument("--bounded-surfaces-file", required=True)
    parser.add_argument("--assignments-file", required=True)
    parser.add_argument("--statistics-file", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--repeat", type=int, required=True)
    args = parser.parse_args()

    paths = {
        "controls": Path(args.controls_file),
        "risk_templates": Path(args.risk_templates_file),
        "bounded_surfaces": Path(args.bounded_surfaces_file),
        "assignments": Path(args.assignments_file),
        "statistics": Path(args.statistics_file),
    }
    raw_inputs = {name: path.read_bytes() for name, path in paths.items()}
    for name, raw in raw_inputs.items():
        if sha256_bytes(raw) != EXPECTED_HASHES[name]:
            raise RuntimeError(f"E05 {name} hash mismatch")

    controls = json.loads(raw_inputs["controls"])["controls"]
    templates = json.loads(raw_inputs["risk_templates"])
    bounded_payload = json.loads(raw_inputs["bounded_surfaces"])
    contexts = bounded_surface_index(bounded_payload)
    assignments = assignment_index(
        json.loads(raw_inputs["assignments"]), controls, contexts
    )
    statistics = json.loads(raw_inputs["statistics"])
    if statistics.get("training_samples") != 930:
        raise RuntimeError("E05 statistics must declare 930 fitted samples")

    client = llm_tools_api.patient_client_init(args.model)
    model_name = args.model.split("@")[0]
    selector = BoundedSurfaceSelector(
        client,
        model_name,
        bounded_payload,
        seed_base=20260814,
    )
    risk_adapter = DeterministicRiskSurfaceAdapter(templates)

    selectors = []
    for control in sorted(controls, key=lambda row: row["control_id"]):
        result = selector.select(
            control["control_id"], assignments[control["control_id"]]
        )
        result["forbidden_prompt_findings"] = e05_forbidden_prompt_findings(
            result["prompt"], control
        )
        selectors.append(result)
    selectors_by_id = {row["control_id"]: row for row in selectors}

    trajectories = []
    for arm_id in ARM_IDS:
        for control in sorted(controls, key=lambda row: row["control_id"]):
            trajectories.append(run_ablation_trajectory(
                control,
                arm_id,
                selectors_by_id[control["control_id"]]["delivered_utterance"],
                risk_adapter,
                statistics,
                bank_id="formal",
            ))

    payload = {
        "experiment_id": "E05",
        "repeat": args.repeat,
        "input_hashes": EXPECTED_HASHES,
        "model": model_name,
        "statistics_source": "fitted-side paper930 summary only",
        "risk_template_bank": "formal",
        "selector_output_count": len(selectors),
        "trajectory_count": len(trajectories),
        "trajectory_counts_by_arm": dict(sorted(Counter(
            row["arm_id"] for row in trajectories
        ).items())),
        "deterministic_risk_surface_count": sum(
            len(row["risk_surfaces"]) for row in trajectories
        ),
        "answered_question_counts_by_arm": {
            arm_id: sum(
                row["total_question_count"]
                for row in trajectories
                if row["arm_id"] == arm_id
            )
            for arm_id in ARM_IDS
        },
        "fallback_count": sum(row["fallback_used"] for row in selectors),
        "repair_count": sum(row["repair_used"] for row in selectors),
        "regeneration_count": sum(row["regeneration_count"] for row in selectors),
        "free_ordinary_text_count": sum(
            row["free_ordinary_text_generated"] for row in selectors
        ),
        "output_rewrite_count": sum(row["output_rewritten"] for row in selectors),
        "hand_selection_count": sum(row["hand_selected"] for row in selectors),
        "selector_outputs": selectors,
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
        "selectors": len(selectors),
        "schema_valid": sum(row["schema_valid"] for row in selectors),
        "trajectories": len(trajectories),
        "risk_surfaces": payload["deterministic_risk_surface_count"],
        "questions_by_arm": payload["answered_question_counts_by_arm"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
