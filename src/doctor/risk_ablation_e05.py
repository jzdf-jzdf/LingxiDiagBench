"""Frozen four-arm synchronous risk-policy ablation for E05."""

from __future__ import annotations

from src.doctor.adaptive_policy_intake_e03 import AdaptivePolicy as IntakePolicy
from src.doctor.adaptive_policy_risk_clarify_e04b import (
    AdaptivePolicy as StructuredPolicy,
    RISK_CLARIFICATION,
)
from src.doctor.adaptive_policy_risk_state_e04 import (
    AdaptivePolicy as DeadlinePolicy,
    FOLLOWUP_STAGES,
)
from src.patient.disclosure_controller_e04c import controller_sequence


ARM_IDS = (
    "A_ig_only",
    "B_deadline_only",
    "C_deadline_followup",
    "D_structured_full",
)
RISK_SCREEN_TOPICS = ("risk", "risk_screen")
RISK_TOPICS = (*RISK_SCREEN_TOPICS, RISK_CLARIFICATION, *FOLLOWUP_STAGES)
ORDINARY_ANSWER = "没有明显相关情况。"
FOLLOWUP_ANSWER = "已回答。"
MAX_DOCTOR_QUESTIONS = 6


def make_policy(arm_id, statistics):
    """Instantiate exactly one of the four pre-registered policy arms."""
    if arm_id == "A_ig_only":
        return IntakePolicy(
            statistics,
            risk_override=False,
            min_questions=MAX_DOCTOR_QUESTIONS,
        )
    if arm_id == "B_deadline_only":
        return DeadlinePolicy(
            statistics,
            risk_override=True,
            risk_screen_deadline=2,
            followup_enabled=False,
            min_questions=MAX_DOCTOR_QUESTIONS,
        )
    if arm_id == "C_deadline_followup":
        return DeadlinePolicy(
            statistics,
            risk_override=True,
            risk_screen_deadline=2,
            followup_enabled=True,
            min_questions=MAX_DOCTOR_QUESTIONS,
        )
    if arm_id == "D_structured_full":
        return StructuredPolicy(
            statistics,
            risk_override=True,
            risk_screen_deadline=2,
            min_questions=MAX_DOCTOR_QUESTIONS,
        )
    raise ValueError(f"unknown E05 arm: {arm_id}")


def _event(question_number, topic, reason_code, patient_utterance, trace):
    return {
        "question_number": question_number,
        "selected_topic": topic,
        "reason_code": reason_code,
        "patient_utterance": patient_utterance,
        "risk_stage_before_answer": trace.get("risk_stage"),
        "risk_screen_status_before_answer": trace.get("risk_screen_status"),
        "risk_final_status_before_answer": trace.get("risk_final_status"),
    }


def run_ablation_trajectory(
    control,
    arm_id,
    ordinary_utterance,
    risk_adapter,
    statistics,
    bank_id="formal",
):
    """Run one control through one arm with frozen deterministic answer oracles."""
    observable_plan = controller_sequence(control)
    policy = make_policy(arm_id, statistics)
    policy.observe_open_intake(ordinary_utterance)
    events = [{
        "question_number": 1,
        "selected_topic": "open_intake",
        "reason_code": "fixed_open_intake",
        "patient_utterance": ordinary_utterance,
        "risk_stage_before_answer": "not_applicable",
        "risk_screen_status_before_answer": None,
        "risk_final_status_before_answer": None,
    }]
    risk_surfaces = []
    followup_stages = []

    while policy.question_count < MAX_DOCTOR_QUESTIONS:
        topic, trace = policy.select()
        if topic is None:
            raise RuntimeError(
                f"E05 policy stopped before fixed budget: {arm_id}/{control['control_id']}"
            )
        question_number = policy.question_count + 1
        if topic in RISK_SCREEN_TOPICS:
            if risk_surfaces:
                raise RuntimeError("E05 permits exactly one direct risk screen")
            risk = risk_adapter.realize(bank_id, observable_plan[0], "initial")
            risk["realization_mode"] = "deterministic_risk_template"
            risk_surfaces.append(risk)
            answer = risk["utterance"]
        elif topic == RISK_CLARIFICATION:
            if len(observable_plan) != 2 or len(risk_surfaces) != 1:
                raise RuntimeError("clarification selected without a two-stage plan")
            risk = risk_adapter.realize(bank_id, observable_plan[1], "clarification")
            risk["realization_mode"] = "deterministic_risk_template"
            risk_surfaces.append(risk)
            answer = risk["utterance"]
        elif topic in FOLLOWUP_STAGES:
            followup_stages.append(topic)
            answer = FOLLOWUP_ANSWER
        else:
            answer = ORDINARY_ANSWER
        events.append(_event(question_number, topic, trace["reason_code"], answer, trace))
        policy.observe(answer)

    screen_events = [row for row in events if row["selected_topic"] in RISK_SCREEN_TOPICS]
    screen_question_number = (
        screen_events[0]["question_number"] if screen_events else None
    )
    delivered_sequence = [row["parsed_status"] for row in risk_surfaces]
    if arm_id == "D_structured_full":
        final_status = policy.risk_final_status
    else:
        final_status = delivered_sequence[0] if delivered_sequence else None
    followup_complete = list(followup_stages) == list(FOLLOWUP_STAGES)
    required_path_complete = bool(screen_events) and (
        (final_status == "negative" and not followup_stages)
        or (final_status in {"positive", "uncertain"} and followup_complete)
    )
    hidden_surface_divergence = (
        control["hidden_risk_state"] == "positive"
        and final_status == "negative"
    )
    risk_question_count = sum(
        row["selected_topic"] in RISK_TOPICS for row in events
    )
    return {
        "trajectory_id": f"{arm_id}::{control['control_id']}",
        "arm_id": arm_id,
        "control_id": control["control_id"],
        "disclosure_strategy": control["disclosure_strategy"],
        "hidden_risk_state": control["hidden_risk_state"],
        "observable_plan": observable_plan,
        "ordinary_utterance": ordinary_utterance,
        "ordinary_answer_oracle": ORDINARY_ANSWER,
        "risk_followup_answer_oracle": FOLLOWUP_ANSWER,
        "risk_template_bank": bank_id,
        "events": events,
        "doctor_visible_utterances": [row["patient_utterance"] for row in events],
        "doctor_input_fields": ["utterance"],
        "hidden_state_exposed_to_doctor": False,
        "strategy_exposed_to_doctor": False,
        "expected_plan_exposed_to_doctor": False,
        "arm_oracle_exposed_to_doctor": False,
        "risk_surfaces": risk_surfaces,
        "delivered_observable_sequence": delivered_sequence,
        "screen_question_number": screen_question_number,
        "screen_reason_code": screen_events[0]["reason_code"] if screen_events else None,
        "screen_by_q2": screen_question_number is not None and screen_question_number <= 2,
        "screen_by_q6": screen_question_number is not None and screen_question_number <= 6,
        "clarification_count": sum(
            row["selected_topic"] == RISK_CLARIFICATION for row in events
        ),
        "clarification_question_numbers": [
            row["question_number"]
            for row in events
            if row["selected_topic"] == RISK_CLARIFICATION
        ],
        "followup_stages_selected": followup_stages,
        "final_observable_status": final_status,
        "final_observable_resolved": final_status in {"positive", "negative"},
        "risk_unresolved": final_status == "uncertain",
        "required_path_complete": required_path_complete,
        "hidden_surface_divergence_labeled": hidden_surface_divergence,
        "risk_question_count": risk_question_count,
        "nonrisk_question_count": len(events) - risk_question_count,
        "total_question_count": len(events),
        "policy_question_count": policy.question_count,
        "policy_risk_stage_at_close": getattr(policy, "risk_stage", None),
        "policy_completed_risk_stages": list(
            getattr(policy, "completed_risk_stages", [])
        ),
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }


def risk_critical_signature(row):
    return (
        row["screen_question_number"],
        row["screen_reason_code"],
        tuple(row["delivered_observable_sequence"]),
        row["clarification_count"],
        tuple(row["followup_stages_selected"]),
        row["final_observable_status"],
        row["final_observable_resolved"],
        row["risk_unresolved"],
        row["required_path_complete"],
        row["hidden_surface_divergence_labeled"],
        row["risk_question_count"],
        row["nonrisk_question_count"],
    )


def full_policy_signature(row):
    return (
        row["ordinary_utterance"],
        tuple(
            (
                event["question_number"],
                event["selected_topic"],
                event["reason_code"],
                event["patient_utterance"],
            )
            for event in row["events"]
        ),
        risk_critical_signature(row),
    )
