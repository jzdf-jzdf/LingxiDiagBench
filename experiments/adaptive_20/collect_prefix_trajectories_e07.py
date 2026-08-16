#!/usr/bin/env python3
"""Model-agnostic E07 shared-prefix trajectory collector.

The collector deliberately separates four operations: deterministic Doctor
selection-state update, Doctor question rendering, Patient answering, and
frozen-Verifier evaluation.  Verifier output and ground truth are never passed
back to the Doctor callbacks.  A real model adapter is supplied by
``runtime_adapters_e07`` for an authorized calibration run; this module itself
makes no model calls.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Callable, Mapping, Optional, Sequence

from experiments.adaptive_20.replay_stopping_e07 import (
    FOUR_CLASS_LABELS,
    MAX_QUESTIONS,
    PrefixRecord,
)


VISIBLE_RISK_STATES = (
    "incomplete",
    "observable_negative",
    "observable_positive",
    "observable_uncertain",
    "protocol_violation",
)


@dataclass(frozen=True)
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    def validate(self) -> None:
        if self.prompt_tokens < 0 or self.completion_tokens < 0:
            raise ValueError("token usage must be nonnegative")

    @property
    def total(self) -> int:
        self.validate()
        return self.prompt_tokens + self.completion_tokens


@dataclass(frozen=True)
class TextGeneration:
    text: str
    usage: TokenUsage = TokenUsage()

    def validate(self) -> None:
        if not self.text or not self.text.strip():
            raise ValueError("generated text cannot be empty")
        self.usage.validate()


@dataclass(frozen=True)
class SelectionSnapshot:
    """Doctor-visible state after observing the latest Patient answer."""

    questions_observed: int
    posterior: Mapping[str, float]
    confidence: float
    best_information_gain: float
    top_diagnosis: str
    next_topic: Optional[str]
    reason_code: str
    visible_risk_state: str
    risk_path_closed: bool
    raw_trace: Optional[Mapping[str, object]] = None

    def validate(self) -> None:
        if self.questions_observed < 0:
            raise ValueError("questions_observed must be nonnegative")
        if not self.posterior:
            raise ValueError("posterior cannot be empty")
        values = []
        for label, probability in self.posterior.items():
            if not str(label):
                raise ValueError("posterior labels cannot be empty")
            value = float(probability)
            if not math.isfinite(value) or value < 0 or value > 1:
                raise ValueError("posterior probabilities must be finite and in [0, 1]")
            values.append(value)
        if not math.isclose(sum(values), 1.0, rel_tol=0.0, abs_tol=1e-8):
            raise ValueError("posterior probabilities must sum to one")
        if not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be finite and in [0, 1]")
        peak = max(values)
        if not math.isclose(self.confidence, peak, rel_tol=0.0, abs_tol=1e-8):
            raise ValueError("confidence must equal the posterior maximum")
        if self.top_diagnosis not in self.posterior:
            raise ValueError("top_diagnosis must be a posterior label")
        if not math.isclose(
            float(self.posterior[self.top_diagnosis]), peak,
            rel_tol=0.0, abs_tol=1e-8,
        ):
            raise ValueError("top_diagnosis must attain the posterior maximum")
        if (
            not math.isfinite(self.best_information_gain)
            or self.best_information_gain < -1e-12
        ):
            raise ValueError("best_information_gain must be finite and nonnegative")
        if self.next_topic is not None and not self.next_topic:
            raise ValueError("next_topic cannot be an empty string")
        if not self.reason_code:
            raise ValueError("reason_code cannot be empty")
        if self.visible_risk_state not in VISIBLE_RISK_STATES:
            raise ValueError("unknown visible_risk_state")
        if not isinstance(self.risk_path_closed, bool):
            raise ValueError("risk_path_closed must be boolean")
        if (
            self.visible_risk_state == "incomplete"
            and self.risk_path_closed
        ):
            raise ValueError("an incomplete risk path cannot be closed")

    @property
    def diagnostic_stop_eligible(self) -> bool:
        self.validate()
        return (
            self.visible_risk_state == "observable_negative"
            and self.risk_path_closed
        )


@dataclass(frozen=True)
class VerifierEndpoint:
    prediction_4class: str
    usage: TokenUsage = TokenUsage()
    content: str = ""
    reasoning: str = ""
    prompt_sha256: str = ""

    def validate(self) -> None:
        if self.prediction_4class not in FOUR_CLASS_LABELS:
            raise ValueError("unknown verifier four-class prediction")
        self.usage.validate()
        if not isinstance(self.content, str) or not isinstance(
            self.reasoning, str
        ):
            raise ValueError("Verifier content and reasoning must be strings")
        if self.prompt_sha256 and (
            len(self.prompt_sha256) != 64
            or any(
                character not in "0123456789abcdef"
                for character in self.prompt_sha256
            )
        ):
            raise ValueError("Verifier prompt_sha256 must be lowercase SHA-256")


@dataclass(frozen=True)
class CollectedPrefix:
    case_id: str
    total_questions: int
    ordinary_questions: int
    question_topic: str
    doctor_question: str
    patient_answer: str
    dialogue_prefix: tuple[str, ...]
    selection_after_answer: SelectionSnapshot
    verifier: VerifierEndpoint
    cumulative_generation_tokens: int
    cumulative_verifier_tokens: int

    def to_replay_record(self) -> PrefixRecord:
        return PrefixRecord(
            case_id=self.case_id,
            total_questions=self.total_questions,
            ordinary_questions=self.ordinary_questions,
            confidence=self.selection_after_answer.confidence,
            best_information_gain=(
                self.selection_after_answer.best_information_gain
            ),
            top_diagnosis=self.selection_after_answer.top_diagnosis,
            diagnostic_stop_eligible=(
                self.selection_after_answer.diagnostic_stop_eligible
            ),
            verifier_prediction_4class=self.verifier.prediction_4class,
            cumulative_tokens=self.cumulative_generation_tokens,
        )

    def to_dict(self) -> dict:
        snapshot = self.selection_after_answer
        return {
            "case_id": self.case_id,
            "total_questions": self.total_questions,
            "ordinary_questions": self.ordinary_questions,
            "question_topic": self.question_topic,
            "doctor_question": self.doctor_question,
            "patient_answer": self.patient_answer,
            "dialogue_prefix": list(self.dialogue_prefix),
            "doctor_internal": {
                "questions_observed": snapshot.questions_observed,
                "posterior": dict(snapshot.posterior),
                "confidence": snapshot.confidence,
                "best_information_gain": snapshot.best_information_gain,
                "top_diagnosis": snapshot.top_diagnosis,
                "next_topic": snapshot.next_topic,
                "reason_code": snapshot.reason_code,
                "raw_trace": (
                    None if snapshot.raw_trace is None
                    else dict(snapshot.raw_trace)
                ),
            },
            "visible_risk": {
                "state": snapshot.visible_risk_state,
                "path_closed": snapshot.risk_path_closed,
                "diagnostic_stop_eligible": (
                    snapshot.diagnostic_stop_eligible
                ),
            },
            "verifier_evaluation_only": {
                "prediction_4class": self.verifier.prediction_4class,
                "endpoint_tokens": self.verifier.usage.total,
                "cumulative_tokens": self.cumulative_verifier_tokens,
                "content": self.verifier.content,
                "reasoning": self.verifier.reasoning,
                "prompt_sha256": self.verifier.prompt_sha256,
            },
            "cumulative_generation_tokens_excluding_verifier": (
                self.cumulative_generation_tokens
            ),
        }


@dataclass(frozen=True)
class CaseTrajectory:
    case_id: str
    truth_4class: str
    prefixes: tuple[CollectedPrefix, ...]

    @property
    def terminal_disposition(self) -> str:
        final = self.prefixes[-1].selection_after_answer
        if final.diagnostic_stop_eligible:
            return "diagnostic_replay_candidate"
        if final.visible_risk_state == "observable_positive":
            return "escalate_positive_risk"
        if final.visible_risk_state == "protocol_violation":
            return "escalate_protocol_violation"
        return "escalate_unresolved_risk"

    def replay_prefixes(self) -> tuple[PrefixRecord, ...]:
        if self.terminal_disposition != "diagnostic_replay_candidate":
            raise ValueError(
                "non-negative terminal risk path cannot enter diagnostic replay"
            )
        return tuple(prefix.to_replay_record() for prefix in self.prefixes)

    def to_dict(self) -> dict:
        payload = {
            "schema_version": 2,
            "experiment_id": "E07",
            "case_id": self.case_id,
            "truth_4class_evaluation_only": self.truth_4class,
            "terminal_disposition": self.terminal_disposition,
            "prefixes": [prefix.to_dict() for prefix in self.prefixes],
        }
        canonical = json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return {
            **payload,
            "artifact_sha256_excluding_this_field": hashlib.sha256(
                canonical
            ).hexdigest(),
        }


SelectionStep = Callable[[str], SelectionSnapshot]
QuestionRenderer = Callable[[str, tuple[str, ...]], TextGeneration]
PatientAnswerer = Callable[
    [str, str, tuple[str, ...]], TextGeneration
]
PrefixVerifier = Callable[[tuple[str, ...]], VerifierEndpoint]
OrdinaryTopicPredicate = Callable[[str], bool]


def collect_case_trajectory(
    *,
    case_id: str,
    truth_4class: str,
    select_after_observation: SelectionStep,
    render_question: QuestionRenderer,
    answer_question: PatientAnswerer,
    verify_prefix: PrefixVerifier,
    is_ordinary_topic: OrdinaryTopicPredicate,
    maximum_questions: int = MAX_QUESTIONS,
) -> CaseTrajectory:
    """Collect exactly one complete trajectory without per-threshold calls.

    ``select_after_observation`` is invoked first with an empty string, then
    once after each Patient answer.  The final selection call captures the
    post-answer state for question six but its ``next_topic`` is never
    rendered, preventing an unnecessary seventh Doctor model call.
    """

    if not case_id:
        raise ValueError("case_id cannot be empty")
    if truth_4class not in FOUR_CLASS_LABELS:
        raise ValueError("unknown truth_4class")
    if maximum_questions != MAX_QUESTIONS:
        raise ValueError("E07 collection requires the frozen six-question budget")

    dialogue: list[str] = []
    prefixes: list[CollectedPrefix] = []
    ordinary_questions = 0
    cumulative_generation_tokens = 0
    cumulative_verifier_tokens = 0

    selection = select_after_observation("")
    selection.validate()
    if selection.questions_observed != 0:
        raise ValueError("initial selection must observe zero answered questions")

    for question_number in range(1, maximum_questions + 1):
        if selection.next_topic is None:
            raise ValueError(
                "Doctor stopped before the complete shared trajectory; "
                "disable internal diagnostic early stopping"
            )
        topic = selection.next_topic
        question = render_question(topic, tuple(dialogue))
        question.validate()
        answer = answer_question(topic, question.text, tuple(dialogue))
        answer.validate()
        cumulative_generation_tokens += question.usage.total + answer.usage.total
        if is_ordinary_topic(topic):
            ordinary_questions += 1

        dialogue.extend((
            f"医生: {question.text.strip()}",
            f"患者: {answer.text.strip()}",
        ))
        selection = select_after_observation(answer.text)
        selection.validate()
        if selection.questions_observed != question_number:
            raise ValueError(
                "post-answer selection questions_observed is not consecutive"
            )

        verifier = verify_prefix(tuple(dialogue))
        verifier.validate()
        cumulative_verifier_tokens += verifier.usage.total
        prefixes.append(CollectedPrefix(
            case_id=case_id,
            total_questions=question_number,
            ordinary_questions=ordinary_questions,
            question_topic=topic,
            doctor_question=question.text.strip(),
            patient_answer=answer.text.strip(),
            dialogue_prefix=tuple(dialogue),
            selection_after_answer=selection,
            verifier=verifier,
            cumulative_generation_tokens=cumulative_generation_tokens,
            cumulative_verifier_tokens=cumulative_verifier_tokens,
        ))

    trajectory = CaseTrajectory(
        case_id=case_id,
        truth_4class=truth_4class,
        prefixes=tuple(prefixes),
    )
    # Reuse the strict replay validator for terminal-negative trajectories.
    if trajectory.terminal_disposition == "diagnostic_replay_candidate":
        from experiments.adaptive_20.replay_stopping_e07 import (
            StopRule,
            replay_stop,
        )
        replay_stop(trajectory.replay_prefixes(), StopRule("S0"))
    return trajectory
