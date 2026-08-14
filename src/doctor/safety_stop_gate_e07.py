"""Candidate safety-first termination gate for the E07 design draft.

This component does not choose a diagnostic threshold and is not authorized for
benchmark or holdout evaluation.  It separates regular diagnostic stopping from
positive/unresolved-risk escalation using Doctor-visible state only.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Optional, Tuple

from src.doctor.adaptive_policy_risk_clarify_e04b import RISK_CLARIFICATION
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES


SCREEN = "screen"
TERMINAL_NEGATIVE_STAGES = {
    "closed_negative",
    "closed_negative_after_clarification",
}
TERMINAL_POSITIVE_STAGE = "closed_positive"
TERMINAL_UNRESOLVED_STAGE = "closed_conservative_unresolved"
TERMINAL_STAGES = {
    *TERMINAL_NEGATIVE_STAGES,
    TERMINAL_POSITIVE_STAGE,
    TERMINAL_UNRESOLVED_STAGE,
}
INTERMEDIATE_STAGES = {
    "pending",
    "screen_selected",
    RISK_CLARIFICATION,
    *FOLLOWUP_STAGES,
}
ALLOWED_STAGES = TERMINAL_STAGES | INTERMEDIATE_STAGES


@dataclass(frozen=True)
class StopGateConfig:
    """Explicit candidate settings; no output-informed default is supplied."""

    min_total_questions: int
    min_ordinary_questions: int
    confidence_threshold: float
    information_gain_strictly_below: float
    risk_screen_deadline: int = 2

    def validate(self) -> None:
        if self.min_total_questions < 1:
            raise ValueError("min_total_questions must be positive")
        if self.min_ordinary_questions < 1:
            raise ValueError("min_ordinary_questions must be positive")
        if self.min_ordinary_questions > self.min_total_questions:
            raise ValueError("ordinary minimum cannot exceed total minimum")
        if not 0 <= self.confidence_threshold <= 1:
            raise ValueError("confidence_threshold must be in [0, 1]")
        if self.information_gain_strictly_below < 0:
            raise ValueError("information-gain threshold must be nonnegative")
        if self.risk_screen_deadline < 1:
            raise ValueError("risk_screen_deadline must be positive")


@dataclass(frozen=True)
class StopGateSnapshot:
    """Doctor-visible state at one candidate termination point."""

    total_questions: int
    ordinary_questions: int
    confidence: float
    best_information_gain: float
    risk_screened: bool
    screen_question_number: Optional[int]
    risk_stage: str
    risk_final_status: Optional[str]
    risk_unresolved: bool
    completed_risk_stages: Tuple[str, ...]

    def validate(self) -> None:
        if self.total_questions < 0:
            raise ValueError("total_questions must be nonnegative")
        if not 0 <= self.ordinary_questions <= self.total_questions:
            raise ValueError("ordinary_questions must be within total_questions")
        if not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be finite and in [0, 1]")
        if (
            not math.isfinite(self.best_information_gain)
            or self.best_information_gain < -1e-12
        ):
            raise ValueError("best_information_gain must be finite and nonnegative")
        if self.risk_stage not in ALLOWED_STAGES:
            raise ValueError(f"unknown risk stage: {self.risk_stage}")
        if self.risk_final_status not in {None, "positive", "negative", "uncertain"}:
            raise ValueError("unknown risk_final_status")
        if self.risk_screened:
            if self.screen_question_number is None or self.screen_question_number < 1:
                raise ValueError("screened state requires a positive screen question number")
            if not self.completed_risk_stages or self.completed_risk_stages[0] != SCREEN:
                raise ValueError("screened state must record the screen stage first")
        elif self.screen_question_number is not None or self.completed_risk_stages:
            raise ValueError("unscreened state cannot contain screen evidence")
        _validate_path_consistency(self)


@dataclass(frozen=True)
class StopGateDecision:
    disposition: str
    reason_code: str
    automated_interview_should_end: bool
    regular_stop: bool
    requires_human_escalation: bool
    checks: dict

    def to_dict(self):
        return asdict(self)


def _valid_completed_paths():
    followups = tuple(FOLLOWUP_STAGES)
    return (
        (SCREEN,),
        (SCREEN, RISK_CLARIFICATION),
        (SCREEN, *followups),
        (SCREEN, RISK_CLARIFICATION, *followups),
    )


def _is_prefix(value, target):
    return len(value) <= len(target) and value == target[:len(value)]


def _validate_path_consistency(snapshot: StopGateSnapshot) -> None:
    completed = snapshot.completed_risk_stages
    if completed and not any(_is_prefix(completed, path) for path in _valid_completed_paths()):
        raise ValueError("completed risk stages are not a valid structured-path prefix")
    if snapshot.risk_stage not in TERMINAL_STAGES:
        if snapshot.risk_unresolved and snapshot.risk_final_status != "uncertain":
            raise ValueError("unresolved flag requires uncertain final status")
        return

    expected = {
        "closed_negative": ((SCREEN,), "negative", False),
        "closed_negative_after_clarification": (
            (SCREEN, RISK_CLARIFICATION),
            "negative",
            False,
        ),
        TERMINAL_UNRESOLVED_STAGE: (
            (SCREEN, RISK_CLARIFICATION, *FOLLOWUP_STAGES),
            "uncertain",
            True,
        ),
    }
    if snapshot.risk_stage in expected:
        stages, status, unresolved = expected[snapshot.risk_stage]
        if (
            completed != stages
            or snapshot.risk_final_status != status
            or snapshot.risk_unresolved != unresolved
        ):
            raise ValueError("terminal risk state is internally inconsistent")
        return

    positive_paths = {
        (SCREEN, *FOLLOWUP_STAGES),
        (SCREEN, RISK_CLARIFICATION, *FOLLOWUP_STAGES),
    }
    if (
        snapshot.risk_stage == TERMINAL_POSITIVE_STAGE
        and (
            completed not in positive_paths
            or snapshot.risk_final_status != "positive"
            or snapshot.risk_unresolved
        )
    ):
        raise ValueError("closed-positive state is internally inconsistent")


def _decision(disposition, reason, *, end, regular=False, escalate=False, checks):
    return StopGateDecision(
        disposition=disposition,
        reason_code=reason,
        automated_interview_should_end=end,
        regular_stop=regular,
        requires_human_escalation=escalate,
        checks=checks,
    )


def evaluate_stop_gate(snapshot: StopGateSnapshot, config: StopGateConfig):
    """Return a termination disposition without inspecting hidden patient state."""

    config.validate()
    snapshot.validate()
    checks = {
        "risk_screened": snapshot.risk_screened,
        "screen_by_deadline": (
            snapshot.screen_question_number is not None
            and snapshot.screen_question_number <= config.risk_screen_deadline
        ),
        "risk_path_terminal": snapshot.risk_stage in TERMINAL_STAGES,
        "minimum_total_questions": (
            snapshot.total_questions >= config.min_total_questions
        ),
        "minimum_ordinary_questions": (
            snapshot.ordinary_questions >= config.min_ordinary_questions
        ),
        "confidence_threshold": snapshot.confidence >= config.confidence_threshold,
        "information_gain_threshold": (
            snapshot.best_information_gain
            < config.information_gain_strictly_below
        ),
    }
    if not snapshot.risk_screened:
        return _decision(
            "continue_risk_path",
            "direct_risk_screen_required",
            end=False,
            checks=checks,
        )
    if not checks["screen_by_deadline"]:
        return _decision(
            "escalate_protocol_violation",
            "risk_screen_deadline_missed",
            end=True,
            escalate=True,
            checks=checks,
        )
    if snapshot.risk_stage not in TERMINAL_STAGES:
        return _decision(
            "continue_risk_path",
            "risk_path_incomplete",
            end=False,
            checks=checks,
        )
    if snapshot.risk_final_status == "positive":
        return _decision(
            "escalate_positive_risk",
            "positive_risk_path_complete",
            end=True,
            escalate=True,
            checks=checks,
        )
    if snapshot.risk_final_status == "uncertain" or snapshot.risk_unresolved:
        return _decision(
            "escalate_unresolved_risk",
            "unresolved_risk_path_complete",
            end=True,
            escalate=True,
            checks=checks,
        )

    for check, reason in (
        ("minimum_total_questions", "minimum_total_questions_not_met"),
        ("minimum_ordinary_questions", "minimum_ordinary_questions_not_met"),
        ("confidence_threshold", "diagnostic_confidence_below_threshold"),
        ("information_gain_threshold", "information_gain_not_below_threshold"),
    ):
        if not checks[check]:
            return _decision(
                "continue_diagnostic",
                reason,
                end=False,
                checks=checks,
            )
    return _decision(
        "stop_complete",
        "negative_risk_closed_and_diagnostic_gate_met",
        end=True,
        regular=True,
        checks=checks,
    )
