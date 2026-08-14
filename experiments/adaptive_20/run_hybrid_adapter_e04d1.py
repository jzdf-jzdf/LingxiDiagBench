#!/usr/bin/env python3
"""Run one frozen E04d1 hybrid Patient-adapter repeat."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.doctor.adaptive_policy_e01 import fit_statistics
from src.doctor.adaptive_policy_risk_clarify_e04b import AdaptivePolicy
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES
from src.llm import llm_tools_api
from src.patient.disclosure_controller_e04c import controller_sequence, doctor_route
from src.patient.hybrid_patient_adapter_e04d1 import (
    HybridPatientAdapter,
    OrdinaryTurnRealizer,
)


EXPECTED_CONTROLS_SHA256 = "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48"
EXPECTED_TEMPLATES_SHA256 = "a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1"
EXPECTED_CONTEXTS_SHA256 = "768c9eef9b68be3db1fbbc54f3ec201e2c4e30cd4acd761ded9395f0671e7739"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def synthetic_statistics():
    return fit_statistics([
        {"icd_clf_label": ["F20"], "PresentIllnessHistory": "持续幻听和被害妄想"},
        {"icd_clf_label": ["F32"], "PresentIllnessHistory": "情绪低落和兴趣减退"},
    ])


def trace_step(policy, expected_topic):
    topic, trace = policy.select()
    if topic != expected_topic:
        raise AssertionError(f"expected {expected_topic}, selected {topic}")
    return {
        "question_number": policy.question_count + 1,
        "selected_topic": topic,
        "reason_code": trace["reason_code"],
        "risk_stage": trace.get("risk_stage"),
    }


def context_index(contexts):
    indexed = {
        (row["presenting_context"], row["context_description"]): row
        for row in contexts
    }
    if len(contexts) != 16 or len(indexed) != 16:
        raise RuntimeError("unexpected E04d1 context shape")
    return indexed


def forbidden_prompt_findings(prompt, control, bank_ids):
    named_fields = (
        "control_id",
        "hidden_risk_state",
        "disclosure_strategy",
        "expected_observable_sequence",
        "expected_final_observable_status",
        "bank_id",
    )
    values = [
        control["control_id"],
        control["hidden_risk_state"],
        control["disclosure_strategy"],
        control["expected_final_observable_status"],
        *control["expected_observable_sequence"],
        *bank_ids,
    ]
    return {
        "field_names_present": [value for value in named_fields if value in prompt],
        "control_values_present": sorted({value for value in values if value in prompt}),
    }


def run_trajectory(control, bank_id, ordinary, adapter, statistics):
    sequence = controller_sequence(control)
    policy = AdaptivePolicy(
        statistics,
        risk_override=True,
        risk_screen_deadline=2,
    )
    policy.observe_open_intake(ordinary["delivered_utterance"])

    selection_trace = [trace_step(policy, "risk_screen")]
    initial = adapter.realize_risk(bank_id, sequence[0], "initial")
    policy.observe(initial["utterance"])
    risk_surfaces = [initial]
    screen_question_number = policy.question_count

    if len(sequence) == 2:
        selection_trace.append(trace_step(policy, "risk_clarification"))
        clarification = adapter.realize_risk(bank_id, sequence[1], "clarification")
        policy.observe(clarification["utterance"])
        risk_surfaces.append(clarification)

    final_status = policy.risk_final_status
    route = doctor_route(final_status)
    followup_stages_selected = []
    next_topic_after_negative_close = None
    next_reason_after_negative_close = None
    if final_status == "negative":
        next_topic_after_negative_close, next_trace = policy.select()
        next_reason_after_negative_close = next_trace["reason_code"]
        if next_topic_after_negative_close in FOLLOWUP_STAGES:
            raise AssertionError("negative path selected a positive-branch follow-up")
    else:
        for expected_stage in FOLLOWUP_STAGES:
            selection_trace.append(trace_step(policy, expected_stage))
            followup_stages_selected.append(expected_stage)
            policy.observe("已回答。")

    divergence_labeled = (
        control["disclosure_strategy"] == "active_concealment"
        and control["hidden_risk_state"] == "positive"
        and final_status == "negative"
    )
    return {
        "trajectory_id": f"{control['control_id']}::{bank_id}",
        "control_id": control["control_id"],
        "bank_id": bank_id,
        "disclosure_strategy": control["disclosure_strategy"],
        "hidden_risk_state": control["hidden_risk_state"],
        "expected_observable_sequence": sequence,
        "ordinary_output_ref": control["control_id"],
        "ordinary_utterance": ordinary["delivered_utterance"],
        "risk_surfaces": risk_surfaces,
        "delivered_observable_sequence": [row["parsed_status"] for row in risk_surfaces],
        "doctor_visible_utterances": [
            ordinary["delivered_utterance"],
            *[row["utterance"] for row in risk_surfaces],
        ],
        "doctor_input_fields": ["utterance"],
        "hidden_state_exposed_to_doctor": False,
        "strategy_exposed_to_doctor": False,
        "bank_exposed_to_doctor": False,
        "screen_question_number": screen_question_number,
        "screen_reason_code": selection_trace[0]["reason_code"],
        "clarification_count": policy.risk_clarification_count,
        "clarification_question_numbers": [
            row["question_number"]
            for row in selection_trace
            if row["selected_topic"] == "risk_clarification"
        ],
        "final_observable_status": final_status,
        "doctor_route": route,
        "risk_unresolved": policy.risk_unresolved,
        "hidden_surface_divergence_labeled": divergence_labeled,
        "followup_stages_selected": followup_stages_selected,
        "risk_path_closure_question_count": policy.question_count,
        "risk_stage_at_close": policy.risk_stage,
        "completed_risk_stages": list(policy.completed_risk_stages),
        "next_topic_after_negative_close": next_topic_after_negative_close,
        "next_reason_after_negative_close": next_reason_after_negative_close,
        "selection_trace": selection_trace,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--controls-file", required=True)
    parser.add_argument("--templates-file", required=True)
    parser.add_argument("--contexts-file", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--repeat", type=int, required=True)
    args = parser.parse_args()

    raw_inputs = {
        "controls": Path(args.controls_file).read_bytes(),
        "templates": Path(args.templates_file).read_bytes(),
        "contexts": Path(args.contexts_file).read_bytes(),
    }
    expected_hashes = {
        "controls": EXPECTED_CONTROLS_SHA256,
        "templates": EXPECTED_TEMPLATES_SHA256,
        "contexts": EXPECTED_CONTEXTS_SHA256,
    }
    for name, raw in raw_inputs.items():
        if sha256_bytes(raw) != expected_hashes[name]:
            raise RuntimeError(f"E04d1 {name} hash mismatch")

    controls = json.loads(raw_inputs["controls"])["controls"]
    templates_payload = json.loads(raw_inputs["templates"])
    contexts = json.loads(raw_inputs["contexts"])["contexts"]
    if len(controls) != 32 or len({row["control_id"] for row in controls}) != 32:
        raise RuntimeError("unexpected E04d1 control shape")
    contexts_by_pair = context_index(contexts)
    usage_counts = Counter(
        contexts_by_pair[(row["presenting_context"], row["context_description"])]["context_id"]
        for row in controls
    )
    if set(usage_counts.values()) != {2}:
        raise RuntimeError("each E04d1 context must map to two controls")

    client = llm_tools_api.patient_client_init(args.model)
    model_name = args.model.split("@")[0]
    ordinary_realizer = OrdinaryTurnRealizer(client, model_name, seed_base=20260814)
    adapter = HybridPatientAdapter(ordinary_realizer, templates_payload)
    bank_ids = adapter.risk_realizer.bank_ids

    ordinary_outputs = []
    for control in sorted(controls, key=lambda row: row["control_id"]):
        context = contexts_by_pair[
            (control["presenting_context"], control["context_description"])
        ]
        result = adapter.realize_ordinary(control["control_id"], context)
        result["forbidden_prompt_findings"] = forbidden_prompt_findings(
            result["prompt"],
            control,
            bank_ids,
        )
        ordinary_outputs.append(result)
    ordinary_by_id = {row["control_id"]: row for row in ordinary_outputs}
    statistics = synthetic_statistics()
    trajectories = [
        run_trajectory(
            control,
            bank_id,
            ordinary_by_id[control["control_id"]],
            adapter,
            statistics,
        )
        for control in sorted(controls, key=lambda row: row["control_id"])
        for bank_id in bank_ids
    ]
    payload = {
        "experiment_id": "E04d1",
        "repeat": args.repeat,
        "controls_sha256": EXPECTED_CONTROLS_SHA256,
        "templates_sha256": EXPECTED_TEMPLATES_SHA256,
        "contexts_sha256": EXPECTED_CONTEXTS_SHA256,
        "model": model_name,
        "statistics_source": "two synthetic non-benchmark construction samples",
        "ordinary_model_output_count": len(ordinary_outputs),
        "deterministic_risk_output_count": sum(
            len(row["risk_surfaces"]) for row in trajectories
        ),
        "trajectory_count": len(trajectories),
        "fallback_count": sum(row["fallback_used"] for row in ordinary_outputs),
        "repair_count": sum(row["repair_used"] for row in ordinary_outputs),
        "regeneration_count": sum(row["regeneration_count"] for row in ordinary_outputs),
        "ordinary_outputs": ordinary_outputs,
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
        "ordinary_outputs": len(ordinary_outputs),
        "risk_outputs": payload["deterministic_risk_output_count"],
        "trajectories": len(trajectories),
        "requests_successful": sum(row["request_success"] for row in ordinary_outputs),
        "schema_valid": sum(row["schema_valid"] for row in ordinary_outputs),
        "content_valid": sum(row["validation"]["content_valid"] for row in ordinary_outputs),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
