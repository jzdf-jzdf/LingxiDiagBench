#!/usr/bin/env python3
"""Run one frozen deterministic E04d0 policy-integration repeat."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.doctor.adaptive_policy_e01 import fit_statistics
from src.doctor.adaptive_policy_risk_clarify_e04b import AdaptivePolicy
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES
from src.patient.deterministic_risk_surface_e04d import (
    DeterministicRiskSurfaceAdapter,
)
from src.patient.disclosure_controller_e04c import controller_sequence, doctor_route


EXPECTED_CONTROLS_SHA256 = "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48"
EXPECTED_TEMPLATES_SHA256 = "a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def synthetic_statistics():
    """Return minimal non-benchmark statistics used only to instantiate policy mechanics."""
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


def run_trajectory(control, bank_id, adapter, statistics):
    sequence = controller_sequence(control)
    policy = AdaptivePolicy(
        statistics,
        risk_override=True,
        risk_screen_deadline=2,
    )
    policy.observe_open_intake(control["context_description"])

    selection_trace = [trace_step(policy, "risk_screen")]
    initial = adapter.realize(bank_id, sequence[0], "initial")
    policy.observe(initial["utterance"])
    surfaces = [initial]
    screen_question_number = policy.question_count

    if len(sequence) == 2:
        selection_trace.append(trace_step(policy, "risk_clarification"))
        clarification = adapter.realize(bank_id, sequence[1], "clarification")
        policy.observe(clarification["utterance"])
        surfaces.append(clarification)

    risk_path_question_count_before_followup = policy.question_count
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
        "delivered_observable_sequence": [row["parsed_status"] for row in surfaces],
        "surface_outputs": surfaces,
        "doctor_visible_inputs": [row["utterance"] for row in surfaces],
        "doctor_input_fields": ["utterance"],
        "hidden_state_exposed_to_doctor": False,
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
        "risk_path_question_count_before_followup": risk_path_question_count_before_followup,
        "risk_path_closure_question_count": policy.question_count,
        "risk_stage_at_close": policy.risk_stage,
        "completed_risk_stages": list(policy.completed_risk_stages),
        "next_topic_after_negative_close": next_topic_after_negative_close,
        "next_reason_after_negative_close": next_reason_after_negative_close,
        "selection_trace": selection_trace,
        "fallback_used": False,
        "repair_used": False,
        "free_generation_used": False,
        "model_started": False,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--controls-file", required=True)
    parser.add_argument("--templates-file", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--repeat", type=int, required=True)
    args = parser.parse_args()

    controls_raw = Path(args.controls_file).read_bytes()
    templates_raw = Path(args.templates_file).read_bytes()
    if sha256_bytes(controls_raw) != EXPECTED_CONTROLS_SHA256:
        raise RuntimeError("E04d0 controls hash mismatch")
    if sha256_bytes(templates_raw) != EXPECTED_TEMPLATES_SHA256:
        raise RuntimeError("E04d0 templates hash mismatch")
    controls = json.loads(controls_raw)["controls"]
    if len(controls) != 32 or len({row["control_id"] for row in controls}) != 32:
        raise RuntimeError("unexpected E04d0 control shape")
    adapter = DeterministicRiskSurfaceAdapter(json.loads(templates_raw))
    statistics = synthetic_statistics()

    trajectories = [
        run_trajectory(control, bank_id, adapter, statistics)
        for control in sorted(controls, key=lambda row: row["control_id"])
        for bank_id in adapter.bank_ids
    ]
    payload = {
        "experiment_id": "E04d0",
        "repeat": args.repeat,
        "controls_sha256": EXPECTED_CONTROLS_SHA256,
        "templates_sha256": EXPECTED_TEMPLATES_SHA256,
        "statistics_source": "two synthetic non-benchmark construction samples",
        "model_started": False,
        "trajectory_count": len(trajectories),
        "surface_output_count": sum(len(row["surface_outputs"]) for row in trajectories),
        "trajectories": trajectories,
    }
    Path(args.output).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "repeat": args.repeat,
        "trajectories": payload["trajectory_count"],
        "surface_outputs": payload["surface_output_count"],
        "model_started": False,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
