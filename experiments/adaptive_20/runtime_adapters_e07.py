#!/usr/bin/env python3
"""Fail-closed runtime adapters for E07 shared-prefix collection.

The adapters expose only the four callbacks accepted by
``collect_case_trajectory``.  Ground truth and Verifier output never enter the
Doctor or Patient adapters.  This module makes no model call at import time.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from numbers import Integral
from pathlib import Path
from typing import Mapping, Optional, Sequence

from experiments.adaptive_20.collect_prefix_trajectories_e07 import (
    SelectionSnapshot,
    TextGeneration,
    TokenUsage,
    VerifierEndpoint,
)
from experiments.adaptive_20.replay_stopping_e07 import MAX_QUESTIONS


EXPECTED_STATS_TRAINING_SAMPLES = 830
EXPECTED_STATS_FILE_SHA256 = (
    "c320c3923c8c44054c75076b8f0e75e0bb154c1f8177b57b43aad9cc15c050d5"
)
EXPECTED_STATS_CANONICAL_SHA256 = (
    "da045c0b050ecc49558123786b6e2273e9c49e83401fa21e65cc7686e5d16c0a"
)
OPEN_INTAKE_TOPIC = "presenting_problem"
OPEN_INTAKE_QUESTION = "你好，最近最让你困扰的情况是什么？"
RISK_TOPICS = frozenset({
    "risk",
    "risk_screen",
    "risk_clarification",
    "risk_method_plan_intent",
    "risk_behavior_recency",
    "risk_factors_protective",
})
NEGATIVE_RISK_STAGES = frozenset({
    "closed_negative",
    "closed_negative_after_clarification",
})


def canonical_mapping_sha256(value: Mapping[str, object]) -> str:
    canonical = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _strict_token_pair(raw: object, *, source: str) -> TokenUsage:
    if not isinstance(raw, (tuple, list)) or len(raw) != 2:
        raise ValueError(f"{source} token usage must be a two-item sequence")
    prompt, completion = raw
    for name, value in (("prompt", prompt), ("completion", completion)):
        if isinstance(value, bool) or not isinstance(value, Integral):
            raise ValueError(f"{source} {name} tokens must be integers")
        if value < 0:
            raise ValueError(f"{source} {name} tokens must be nonnegative")
    return TokenUsage(int(prompt), int(completion))


def _agent_token_usage(agent: object, *, source: str) -> TokenUsage:
    getter = getattr(agent, "get_token_usage", None)
    if not callable(getter):
        raise ValueError(f"{source} must expose get_token_usage()")
    return _strict_token_pair(getter(), source=source)


def _usage_delta(before: TokenUsage, after: TokenUsage, *, source: str) -> TokenUsage:
    prompt = after.prompt_tokens - before.prompt_tokens
    completion = after.completion_tokens - before.completion_tokens
    if prompt < 0 or completion < 0:
        raise ValueError(f"{source} cumulative token usage decreased")
    return TokenUsage(prompt, completion)


def _validate_component_identity(
    component: object, *, module: str, class_name: str, source: str
) -> None:
    cls = component.__class__
    if cls.__module__ != module or cls.__name__ != class_name:
        raise ValueError(
            f"{source} must be exactly {module}.{class_name}; "
            f"got {cls.__module__}.{cls.__name__}"
        )


@dataclass(frozen=True)
class FrozenVerifierContract:
    """Operator- and wrapper-checkable subset of the frozen E02c contract."""

    temperature: float = 0.0
    prompt_derived_seed: bool = True
    max_workers: int = 1
    vllm_batch_invariant: bool = True
    attention_backend: str = "FLASH_ATTN"
    classification_type: str = "4class"

    def validate(self) -> None:
        expected = FrozenVerifierContract()
        if self != expected:
            raise ValueError(f"Verifier contract is not frozen E02c: {self!r}")


class AdaptiveDoctorE07Adapter:
    """Split E04b Doctor policy updates from question rendering."""

    def __init__(
        self,
        doctor: object,
        *,
        stats_path: Path,
        expected_training_samples: int = EXPECTED_STATS_TRAINING_SAMPLES,
        expected_file_sha256: str = EXPECTED_STATS_FILE_SHA256,
        expected_canonical_sha256: str = EXPECTED_STATS_CANONICAL_SHA256,
        risk_screen_deadline: int = 2,
        enforce_component_identity: bool = True,
    ) -> None:
        if enforce_component_identity:
            _validate_component_identity(
                doctor,
                module="src.doctor.doctor_adaptive_risk_clarify_e04b",
                class_name="Doctor",
                source="Doctor",
            )
        self.doctor = doctor
        self.policy = getattr(doctor, "policy", None)
        if self.policy is None:
            raise ValueError("Doctor must expose policy")
        for method in ("posterior", "information_gain", "select"):
            if not callable(getattr(self.policy, method, None)):
                raise ValueError(f"Doctor policy must expose {method}()")
        for attr in (
            "asked_topics", "question_count", "risk_stage", "risk_screened",
            "risk_final_status", "risk_screen_deadline", "statistics",
        ):
            if not hasattr(self.policy, attr):
                raise ValueError(f"Doctor policy missing {attr}")
        if int(self.policy.risk_screen_deadline) != risk_screen_deadline:
            raise ValueError("Doctor risk-screen deadline is not the frozen q2 deadline")
        if not getattr(self.policy, "risk_override", False):
            raise ValueError("Doctor risk override must be enabled")
        if not callable(getattr(doctor, "_render", None)):
            raise ValueError("Doctor must expose _render()")
        if not hasattr(doctor, "turn_index"):
            raise ValueError("Doctor must expose turn_index")
        if int(doctor.turn_index) != 0:
            raise ValueError("Doctor must be a fresh per-case instance")

        stats_path = Path(stats_path)
        if not stats_path.is_file():
            raise ValueError("E07 fit statistics file is missing")
        if _file_sha256(stats_path) != expected_file_sha256:
            raise ValueError("E07 fit statistics file SHA-256 mismatch")
        with stats_path.open(encoding="utf-8") as handle:
            stats = json.load(handle)
        if not isinstance(stats, Mapping):
            raise ValueError("E07 fit statistics must be a JSON object")
        if int(stats.get("training_samples", -1)) != expected_training_samples:
            raise ValueError("E07 fit statistics training-sample count mismatch")
        if canonical_mapping_sha256(stats) != expected_canonical_sha256:
            raise ValueError("E07 fit statistics canonical SHA-256 mismatch")
        if canonical_mapping_sha256(self.policy.statistics) != expected_canonical_sha256:
            raise ValueError("Doctor loaded statistics differ from frozen E07 fit statistics")
        if (
            int(self.policy.question_count) != 0
            or self.policy.asked_topics
            or bool(self.policy.risk_screened)
            or str(self.policy.risk_stage) != "pending"
        ):
            raise ValueError("Doctor policy must be fresh for each case")

        # A shared trajectory must reach q6.  Setting q7 as the earliest internal
        # stop preserves ranking while preventing a diagnostic stop before q6.
        self.policy.min_questions = MAX_QUESTIONS + 1
        self._initial_selected = False
        self._awaiting_response = False
        self._pending_topic: Optional[str] = None
        self._awaiting_open_intake = True

    def _diagnostic_state(self) -> tuple[dict[str, float], float, float, str]:
        posterior = {k: float(v) for k, v in self.policy.posterior().items()}
        if not posterior:
            raise ValueError("Doctor posterior is empty")
        topics = self.policy.statistics.get("topics")
        if not isinstance(topics, Mapping) or not topics:
            raise ValueError("Doctor statistics must contain the frozen topic mapping")
        candidates = [
            topic for topic in topics
            if topic not in self.policy.asked_topics
        ]
        gains = [float(self.policy.information_gain(topic)) for topic in candidates]
        best_ig = max(gains, default=0.0)
        if not math.isfinite(best_ig) or best_ig < -1e-12:
            raise ValueError("Doctor information gain is invalid")
        top = sorted(posterior, key=lambda label: (-posterior[label], label))[0]
        return posterior, posterior[top], max(0.0, best_ig), top

    def _visible_risk(self, next_topic: Optional[str]) -> tuple[str, bool]:
        stage = str(self.policy.risk_stage)
        observed = int(self.policy.question_count)
        if (
            observed >= int(self.policy.risk_screen_deadline)
            and not bool(self.policy.risk_screened)
        ):
            return "protocol_violation", False
        if stage in NEGATIVE_RISK_STAGES:
            return "observable_negative", True
        if stage == "closed_positive":
            return "observable_positive", True
        if stage == "closed_conservative_unresolved":
            return "observable_uncertain", True
        if next_topic is None and not bool(self.policy.risk_screened):
            return "protocol_violation", False
        return "incomplete", False

    def _snapshot(
        self, next_topic: Optional[str], trace: Mapping[str, object]
    ) -> SelectionSnapshot:
        posterior, confidence, best_ig, top = self._diagnostic_state()
        enriched = dict(trace)
        enriched.update({
            "posterior": posterior,
            "confidence": confidence,
            "best_information_gain": best_ig,
            "questions_observed": int(self.policy.question_count),
        })
        risk_state, risk_closed = self._visible_risk(next_topic)
        snapshot = SelectionSnapshot(
            questions_observed=int(self.policy.question_count),
            posterior=posterior,
            confidence=confidence,
            best_information_gain=best_ig,
            top_diagnosis=top,
            next_topic=next_topic,
            reason_code=str(enriched.get("reason_code") or "missing_reason_code"),
            visible_risk_state=risk_state,
            risk_path_closed=risk_closed,
            raw_trace=enriched,
        )
        snapshot.validate()
        return snapshot

    def select_after_observation(self, patient_response: str) -> SelectionSnapshot:
        if not self._initial_selected:
            if patient_response:
                raise ValueError("initial Doctor selection cannot receive a Patient answer")
            self._initial_selected = True
            self._pending_topic = OPEN_INTAKE_TOPIC
            posterior, confidence, best_ig, top = self._diagnostic_state()
            snapshot = SelectionSnapshot(
                questions_observed=0,
                posterior=posterior,
                confidence=confidence,
                best_information_gain=best_ig,
                top_diagnosis=top,
                next_topic=OPEN_INTAKE_TOPIC,
                reason_code="open_intake",
                visible_risk_state="incomplete",
                risk_path_closed=False,
                raw_trace={
                    "reason_code": "open_intake",
                    "selected_topic": OPEN_INTAKE_TOPIC,
                    "questions_observed": 0,
                    "posterior": posterior,
                    "confidence": confidence,
                    "best_information_gain": best_ig,
                },
            )
            snapshot.validate()
            return snapshot
        if not self._awaiting_response:
            raise ValueError("Doctor selection requires one rendered-question response")
        if not patient_response or not patient_response.strip():
            raise ValueError("Patient response cannot be empty")
        self._awaiting_response = False
        if self._awaiting_open_intake:
            observe = getattr(self.policy, "observe_open_intake", None)
            if not callable(observe):
                raise ValueError("Doctor policy must expose observe_open_intake()")
            observe(patient_response)
            self._awaiting_open_intake = False
        else:
            observe = getattr(self.policy, "observe", None)
            if not callable(observe):
                raise ValueError("Doctor policy must expose observe()")
            observe(patient_response)
        next_topic, trace = self.policy.select()
        if not isinstance(trace, Mapping):
            raise ValueError("Doctor selection trace must be a mapping")
        self._pending_topic = next_topic
        return self._snapshot(next_topic, trace)

    def render_question(
        self, topic: str, dialogue: Sequence[str]
    ) -> TextGeneration:
        if topic != self._pending_topic:
            raise ValueError("rendered topic differs from the selected Doctor topic")
        if self._awaiting_response:
            raise ValueError("cannot render another question before observing a response")
        before = _agent_token_usage(self.doctor, source="Doctor")
        if topic == OPEN_INTAKE_TOPIC:
            question = OPEN_INTAKE_QUESTION
        else:
            question = self.doctor._render(topic, list(dialogue))
        after = _agent_token_usage(self.doctor, source="Doctor")
        usage = _usage_delta(before, after, source="Doctor")
        self.doctor.turn_index += 1
        self._awaiting_response = True
        result = TextGeneration(str(question), usage)
        result.validate()
        return result

    @staticmethod
    def is_ordinary_topic(topic: str) -> bool:
        return topic not in RISK_TOPICS


class DeterministicPatientE07Adapter:
    """Expose deterministic Patient V3 answers with per-call token deltas."""

    def __init__(self, patient: object, *, enforce_component_identity: bool = True):
        if enforce_component_identity:
            _validate_component_identity(
                patient,
                module="src.patient.patient_v3det",
                class_name="Patient",
                source="Patient",
            )
        if not callable(getattr(patient, "patient_response_gen", None)):
            raise ValueError("Patient must expose patient_response_gen()")
        for attr in ("_experiment_seed", "_turn_index"):
            if not hasattr(patient, attr):
                raise ValueError(f"deterministic Patient missing {attr}")
        if isinstance(patient._experiment_seed, bool) or not isinstance(
            patient._experiment_seed, Integral
        ):
            raise ValueError("deterministic Patient seed must be an integer")
        if int(patient._turn_index) != 0:
            raise ValueError("Patient must be a fresh per-case instance")
        _agent_token_usage(patient, source="Patient")
        self.patient = patient

    def answer_question(
        self, topic: str, question: str, dialogue: Sequence[str]
    ) -> TextGeneration:
        before = _agent_token_usage(self.patient, source="Patient")
        raw = self.patient.patient_response_gen(topic, list(dialogue), question)
        after = _agent_token_usage(self.patient, source="Patient")
        if not isinstance(raw, (tuple, list)) or not raw:
            raise ValueError("Patient response must be a nonempty sequence")
        result = TextGeneration(
            str(raw[0]), _usage_delta(before, after, source="Patient")
        )
        result.validate()
        return result


class FrozenVerifierE07Adapter:
    """Evaluation-only 4-class Verifier adapter with strict error handling."""

    def __init__(
        self,
        verifier: object,
        *,
        contract: FrozenVerifierContract = FrozenVerifierContract(),
        verify_runtime_wrappers: bool = True,
    ) -> None:
        contract.validate()
        if int(getattr(verifier, "max_workers", -1)) != contract.max_workers:
            raise ValueError("Verifier max_workers must be exactly one")
        if not callable(getattr(verifier, "verify_single", None)):
            raise ValueError("Verifier must expose verify_single()")
        if verify_runtime_wrappers:
            sdk_client = getattr(getattr(verifier, "client", None), "client", None)
            completions = getattr(getattr(sdk_client, "chat", None), "completions", None)
            greedy_identity = (
                getattr(completions.__class__, "__module__", ""),
                getattr(completions.__class__, "__name__", ""),
            )
            seeded = getattr(completions, "_completions", None)
            seeded_identity = (
                getattr(seeded.__class__, "__module__", ""),
                getattr(seeded.__class__, "__name__", ""),
            )
            if greedy_identity != (
                "experiments.adaptive_20.run_eval_repro_greedy",
                "_GreedyCompletions",
            ):
                raise ValueError("Verifier greedy temperature wrapper is missing")
            if seeded_identity != (
                "experiments.adaptive_20.run_eval_repro",
                "_SeededCompletions",
            ):
                raise ValueError("Verifier prompt-derived seed wrapper is missing")
        self.verifier = verifier
        self.contract = contract

    def verify_prefix(self, dialogue: Sequence[str]) -> VerifierEndpoint:
        if not dialogue:
            raise ValueError("Verifier dialogue prefix cannot be empty")
        raw = self.verifier.verify_single(
            "\n".join(str(turn) for turn in dialogue),
            self.contract.classification_type,
        )
        if not isinstance(raw, Mapping):
            raise ValueError("Verifier result must be a mapping")
        if raw.get("error"):
            raise RuntimeError(f"Verifier failed: {raw['error']}")
        for field in ("prediction", "content", "reasoning", "prompt", "tokens"):
            if field not in raw:
                raise ValueError(f"Verifier result missing {field}")
        usage = _strict_token_pair(raw["tokens"], source="Verifier")
        prompt = str(raw["prompt"])
        content = str(raw["content"])
        if not prompt.strip() or not content.strip():
            raise ValueError("Verifier prompt and content must be nonempty")
        if usage.total == 0:
            raise ValueError("Verifier token usage cannot be zero")
        endpoint = VerifierEndpoint(
            prediction_4class=str(raw["prediction"]),
            usage=usage,
            content=content,
            reasoning=str(raw["reasoning"]),
            prompt_sha256=hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        )
        endpoint.validate()
        return endpoint
