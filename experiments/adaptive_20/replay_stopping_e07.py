#!/usr/bin/env python3
"""Offline E07 diagnostic-stopping replay and calibration selection.

The Doctor-internal posterior confidence, expected information gain, and top
diagnosis are stopping signals.  A frozen Verifier prediction is carried only
as an evaluation endpoint and is never inspected by ``replay_stop``.  This
allows one complete six-question trajectory per case to be replayed under all
candidate thresholds without additional Patient or Doctor model calls.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence


FAMILIES = ("S0", "S1", "S2", "S3")
FOUR_CLASS_LABELS = ("Anxiety", "Depression", "Mixed", "Others")
MAX_QUESTIONS = 6
MIN_ORDINARY_GRID = (2, 3, 4)
CONFIDENCE_GRID = (0.70, 0.75, 0.80, 0.85, 0.90)
INFORMATION_GAIN_GRID = (0.01, 0.02, 0.03, 0.05)
STABILITY_GRID = (2, 3)


@dataclass(frozen=True)
class PrefixRecord:
    """One post-answer prefix; verifier output is evaluation-only metadata."""

    case_id: str
    total_questions: int
    ordinary_questions: int
    confidence: float
    best_information_gain: float
    top_diagnosis: str
    diagnostic_stop_eligible: bool
    verifier_prediction_4class: str
    cumulative_tokens: int = 0

    def validate(self) -> None:
        if not self.case_id:
            raise ValueError("case_id cannot be empty")
        if self.total_questions < 1:
            raise ValueError("prefix total_questions must be positive")
        if not 0 <= self.ordinary_questions <= self.total_questions:
            raise ValueError("ordinary_questions must be within total_questions")
        if not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be finite and in [0, 1]")
        if (
            not math.isfinite(self.best_information_gain)
            or self.best_information_gain < -1e-12
        ):
            raise ValueError("best_information_gain must be finite and nonnegative")
        if not self.top_diagnosis:
            raise ValueError("top_diagnosis cannot be empty")
        if not isinstance(self.diagnostic_stop_eligible, bool):
            raise ValueError("diagnostic_stop_eligible must be boolean")
        if self.verifier_prediction_4class not in FOUR_CLASS_LABELS:
            raise ValueError("unknown verifier_prediction_4class")
        if self.cumulative_tokens < 0:
            raise ValueError("cumulative_tokens must be nonnegative")


@dataclass(frozen=True)
class StopRule:
    family: str
    maximum_questions: int = MAX_QUESTIONS
    min_ordinary_questions: Optional[int] = None
    confidence_threshold: Optional[float] = None
    information_gain_strictly_below: Optional[float] = None
    stability_ordinary_updates: Optional[int] = None

    def validate(self) -> None:
        if self.family not in FAMILIES:
            raise ValueError(f"unknown E07 family: {self.family}")
        if self.maximum_questions < 1:
            raise ValueError("maximum_questions must be positive")
        if self.family == "S0":
            if any(value is not None for value in (
                self.min_ordinary_questions,
                self.confidence_threshold,
                self.information_gain_strictly_below,
                self.stability_ordinary_updates,
            )):
                raise ValueError("S0 cannot contain adaptive thresholds")
            return
        if (
            self.min_ordinary_questions is None
            or self.min_ordinary_questions < 1
            or self.min_ordinary_questions > self.maximum_questions
        ):
            raise ValueError("adaptive rules require a valid ordinary minimum")
        if (
            self.confidence_threshold is None
            or not 0 <= self.confidence_threshold <= 1
        ):
            raise ValueError("adaptive rules require a confidence threshold")

        if self.family == "S1":
            if self.information_gain_strictly_below is not None:
                raise ValueError("S1 must not inspect information gain")
            if self.stability_ordinary_updates is not None:
                raise ValueError("S1 must not inspect stability")
        elif self.family == "S2":
            if (
                self.information_gain_strictly_below is None
                or self.information_gain_strictly_below < 0
            ):
                raise ValueError("S2 requires a nonnegative IG threshold")
            if self.stability_ordinary_updates is not None:
                raise ValueError("S2 must not inspect stability")
        else:
            if (
                self.information_gain_strictly_below is None
                or self.information_gain_strictly_below < 0
            ):
                raise ValueError("S3 requires a nonnegative IG threshold")
            if (
                self.stability_ordinary_updates is None
                or self.stability_ordinary_updates < 2
            ):
                raise ValueError("S3 requires at least two ordinary updates")

    @property
    def rule_id(self) -> str:
        self.validate()
        if self.family == "S0":
            return f"S0_qmax{self.maximum_questions}"
        parts = [
            self.family,
            f"qmax{self.maximum_questions}",
            f"ordinary{self.min_ordinary_questions}",
            f"confidence{self.confidence_threshold:.2f}",
        ]
        if self.family in {"S2", "S3"}:
            parts.append(f"iglt{self.information_gain_strictly_below:.2f}")
        if self.family == "S3":
            parts.append(f"stable{self.stability_ordinary_updates}")
        return "_".join(parts)


@dataclass(frozen=True)
class ReplayResult:
    rule: StopRule
    chosen_prefix: PrefixRecord
    reason_code: str
    regular_early_stop: bool


def candidate_rules() -> tuple[StopRule, ...]:
    rules: list[StopRule] = [StopRule("S0")]
    for minimum in MIN_ORDINARY_GRID:
        for confidence in CONFIDENCE_GRID:
            rules.append(StopRule(
                "S1",
                min_ordinary_questions=minimum,
                confidence_threshold=confidence,
            ))
            for ig_threshold in INFORMATION_GAIN_GRID:
                rules.append(StopRule(
                    "S2",
                    min_ordinary_questions=minimum,
                    confidence_threshold=confidence,
                    information_gain_strictly_below=ig_threshold,
                ))
                for stability in STABILITY_GRID:
                    rules.append(StopRule(
                        "S3",
                        min_ordinary_questions=minimum,
                        confidence_threshold=confidence,
                        information_gain_strictly_below=ig_threshold,
                        stability_ordinary_updates=stability,
                    ))
    for rule in rules:
        rule.validate()
    if len({rule.rule_id for rule in rules}) != len(rules):
        raise AssertionError("candidate rule IDs are not unique")
    return tuple(rules)


def _validate_trace(prefixes: Sequence[PrefixRecord], maximum_questions: int) -> None:
    if not prefixes:
        raise ValueError("prefix trace cannot be empty")
    case_ids = {prefix.case_id for prefix in prefixes}
    if len(case_ids) != 1:
        raise ValueError("one replay trace must contain exactly one case")
    previous_total = 0
    previous_ordinary = 0
    previous_tokens = 0
    for prefix in prefixes:
        prefix.validate()
        if prefix.total_questions != previous_total + 1:
            raise ValueError("prefixes must contain every consecutive question")
        if prefix.ordinary_questions < previous_ordinary:
            raise ValueError("ordinary_questions cannot decrease")
        if prefix.ordinary_questions - previous_ordinary not in {0, 1}:
            raise ValueError("one question can add at most one ordinary update")
        if prefix.cumulative_tokens < previous_tokens:
            raise ValueError("cumulative_tokens cannot decrease")
        previous_total = prefix.total_questions
        previous_ordinary = prefix.ordinary_questions
        previous_tokens = prefix.cumulative_tokens
    if prefixes[-1].total_questions != maximum_questions:
        raise ValueError("complete replay trace must end at the frozen maximum budget")
    if not prefixes[-1].diagnostic_stop_eligible:
        raise ValueError("final prefix is not eligible for diagnostic stopping replay")


def _ordinary_top_history(prefixes: Sequence[PrefixRecord]) -> tuple[str, ...]:
    history: list[str] = []
    previous_ordinary = 0
    for prefix in prefixes:
        if prefix.ordinary_questions > previous_ordinary:
            history.append(prefix.top_diagnosis)
            previous_ordinary = prefix.ordinary_questions
    return tuple(history)


def replay_stop(prefixes: Sequence[PrefixRecord], rule: StopRule) -> ReplayResult:
    """Select a prefix without ever reading Verifier predictions."""

    rule.validate()
    _validate_trace(prefixes, rule.maximum_questions)
    for index, prefix in enumerate(prefixes):
        at_budget = prefix.total_questions >= rule.maximum_questions
        if rule.family == "S0":
            if at_budget:
                return ReplayResult(rule, prefix, "maximum_budget", False)
            continue

        enough_ordinary = prefix.ordinary_questions >= rule.min_ordinary_questions
        enough_confidence = prefix.confidence >= rule.confidence_threshold
        low_ig = (
            rule.family == "S1"
            or prefix.best_information_gain < rule.information_gain_strictly_below
        )
        stable = True
        if rule.family == "S3":
            history = _ordinary_top_history(prefixes[:index + 1])
            window = rule.stability_ordinary_updates
            stable = (
                len(history) >= window
                and len(set(history[-window:])) == 1
            )
        if (
            prefix.diagnostic_stop_eligible
            and enough_ordinary
            and enough_confidence
            and low_ig
            and stable
        ):
            return ReplayResult(
                rule,
                prefix,
                f"{rule.family.lower()}_diagnostic_gate_met",
                prefix.total_questions < rule.maximum_questions,
            )
        if at_budget:
            return ReplayResult(rule, prefix, "maximum_budget", False)
    raise AssertionError("validated trace did not produce a stopping prefix")


@dataclass(frozen=True)
class CaseOutcome:
    case_id: str
    truth_4class: str
    baseline_prediction_4class: str
    candidate_prediction_4class: str
    baseline_questions: int
    candidate_questions: int
    baseline_tokens: int = 0
    candidate_tokens: int = 0

    def validate(self) -> None:
        if not self.case_id:
            raise ValueError("case_id cannot be empty")
        for label in (
            self.truth_4class,
            self.baseline_prediction_4class,
            self.candidate_prediction_4class,
        ):
            if label not in FOUR_CLASS_LABELS:
                raise ValueError(f"unknown four-class label: {label}")
        if not 1 <= self.candidate_questions <= self.baseline_questions:
            raise ValueError("candidate questions must be within the baseline budget")
        if self.baseline_tokens < 0 or not 0 <= self.candidate_tokens <= self.baseline_tokens:
            raise ValueError("candidate tokens must be within the baseline total")


@dataclass(frozen=True)
class CandidateSummary:
    rule: StopRule
    cases: int
    case_ids_sha256: str
    frozen_baseline_sha256: str
    truth_label_counts: tuple[tuple[str, int], ...]
    baseline_accuracy: float
    candidate_accuracy: float
    baseline_macro_f1: float
    candidate_macro_f1: float
    mean_question_saving: float
    mean_token_saving: float
    early_stop_rate: float

    @property
    def macro_f1_difference(self) -> float:
        return self.candidate_macro_f1 - self.baseline_macro_f1

    @property
    def accuracy_difference(self) -> float:
        return self.candidate_accuracy - self.baseline_accuracy


def _accuracy(truth: Sequence[str], prediction: Sequence[str]) -> float:
    return sum(a == b for a, b in zip(truth, prediction)) / len(truth)


def _macro_f1(truth: Sequence[str], prediction: Sequence[str]) -> float:
    scores = []
    for label in FOUR_CLASS_LABELS:
        true_positive = sum(t == label and p == label for t, p in zip(truth, prediction))
        false_positive = sum(t != label and p == label for t, p in zip(truth, prediction))
        false_negative = sum(t == label and p != label for t, p in zip(truth, prediction))
        denominator = 2 * true_positive + false_positive + false_negative
        scores.append(0.0 if denominator == 0 else 2 * true_positive / denominator)
    return sum(scores) / len(scores)


def summarize_candidate(
    rule: StopRule,
    outcomes: Iterable[CaseOutcome],
    *,
    expected_case_ids: Optional[Iterable[str]] = None,
    minimum_per_class: int = 10,
) -> CandidateSummary:
    rows = list(outcomes)
    rule.validate()
    if not rows:
        raise ValueError("candidate outcomes cannot be empty")
    case_ids = {row.case_id for row in rows}
    if len(case_ids) != len(rows):
        raise ValueError("candidate outcomes contain duplicate case IDs")
    if expected_case_ids is not None and case_ids != {
        str(value) for value in expected_case_ids
    }:
        raise ValueError("candidate outcomes do not match the frozen eligible case IDs")
    if minimum_per_class < 1:
        raise ValueError("minimum_per_class must be positive")
    for row in rows:
        row.validate()
    truth_counts = Counter(row.truth_4class for row in rows)
    if set(truth_counts) != set(FOUR_CLASS_LABELS):
        raise ValueError("eligible outcomes must cover all frozen four-class labels")
    if any(truth_counts[label] < minimum_per_class for label in FOUR_CLASS_LABELS):
        raise ValueError("eligible outcomes do not meet the per-class minimum")

    truth = [row.truth_4class for row in rows]
    baseline = [row.baseline_prediction_4class for row in rows]
    candidate = [row.candidate_prediction_4class for row in rows]
    return CandidateSummary(
        rule=rule,
        cases=len(rows),
        case_ids_sha256=hashlib.sha256(
            json.dumps(sorted(case_ids), separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
        frozen_baseline_sha256=hashlib.sha256(json.dumps(
            sorted((
                row.case_id,
                row.truth_4class,
                row.baseline_prediction_4class,
                row.baseline_questions,
                row.baseline_tokens,
            ) for row in rows),
            separators=(",", ":"),
        ).encode("utf-8")).hexdigest(),
        truth_label_counts=tuple(sorted(truth_counts.items())),
        baseline_accuracy=_accuracy(truth, baseline),
        candidate_accuracy=_accuracy(truth, candidate),
        baseline_macro_f1=_macro_f1(truth, baseline),
        candidate_macro_f1=_macro_f1(truth, candidate),
        mean_question_saving=sum(
            row.baseline_questions - row.candidate_questions for row in rows
        ) / len(rows),
        mean_token_saving=sum(
            row.baseline_tokens - row.candidate_tokens for row in rows
        ) / len(rows),
        early_stop_rate=sum(
            row.candidate_questions < row.baseline_questions for row in rows
        ) / len(rows),
    )


def _conservatism_key(rule: StopRule) -> tuple[float, ...]:
    return (
        float(rule.min_ordinary_questions or 0),
        float(rule.confidence_threshold or 0),
        -float(rule.information_gain_strictly_below or math.inf),
        float(rule.stability_ordinary_updates or 0),
    )


def select_calibrated_rule(
    summaries: Iterable[CandidateSummary],
    *,
    family: str,
    benchmark_macro_f1_tolerance: float,
) -> CandidateSummary:
    """Select one rule by a frozen constraint-first lexicographic procedure."""

    if family not in {"S1", "S2", "S3"}:
        raise ValueError("calibration selection is defined only for S1/S2/S3")
    if not 0 <= benchmark_macro_f1_tolerance <= 1:
        raise ValueError("benchmark_macro_f1_tolerance must be in [0, 1]")
    rows = [summary for summary in summaries if summary.rule.family == family]
    if not rows:
        raise ValueError(f"no summaries supplied for family {family}")
    baseline_pairs = {
        (
            summary.cases,
            summary.case_ids_sha256,
            summary.frozen_baseline_sha256,
            summary.truth_label_counts,
            summary.baseline_accuracy,
            summary.baseline_macro_f1,
        )
        for summary in rows
    }
    if len(baseline_pairs) != 1:
        raise ValueError("all rules in one family must share the same S0 baseline")
    qualified = [
        summary for summary in rows
        if summary.macro_f1_difference >= -benchmark_macro_f1_tolerance - 1e-12
    ]
    if not qualified:
        raise ValueError(f"no {family} rule meets the frozen benchmark tolerance")

    ranked = sorted(
        qualified,
        key=lambda summary: (
            -summary.mean_question_saving,
            -summary.macro_f1_difference,
            -summary.accuracy_difference,
            tuple(-value for value in _conservatism_key(summary.rule)),
            summary.rule.rule_id,
        ),
    )
    return ranked[0]
