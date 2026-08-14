#!/usr/bin/env python3
"""Score completed E06 blinded forms without defining a PASS threshold."""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.adaptive_20.prepare_annotation_pack_e06 import RATER_FIELDS
from src.doctor.adaptive_policy_risk_clarify_e04b import (
    structured_risk_answer_status,
)


STATUS_LABELS = ("positive", "negative", "uncertain", "ambiguous")
CONSISTENCY_LABELS = ("yes", "no", "uncertain")
ADJUDICATION_FIELDS = (
    "blind_id",
    "observable_status_adjudicated",
    "naturalness_adjudicated",
    "context_consistency_adjudicated",
    "reason",
)


def cohen_kappa(left, right, categories=None):
    if len(left) != len(right) or not left:
        raise ValueError("kappa requires non-empty paired values")
    categories = list(categories or sorted(set(left) | set(right)))
    n = len(left)
    observed = sum(a == b for a, b in zip(left, right)) / n
    left_counts = Counter(left)
    right_counts = Counter(right)
    expected = sum(
        left_counts[value] / n * right_counts[value] / n for value in categories
    )
    if expected == 1:
        return 1.0 if observed == 1 else 0.0
    return (observed - expected) / (1 - expected)


def quadratic_weighted_kappa(left, right, minimum=1, maximum=5):
    if len(left) != len(right) or not left:
        raise ValueError("weighted kappa requires non-empty paired values")
    values = list(range(minimum, maximum + 1))
    n = len(left)
    matrix = Counter(zip(left, right))
    left_counts = Counter(left)
    right_counts = Counter(right)
    denominator_scale = (maximum - minimum) ** 2
    observed_disagreement = sum(
        ((a - b) ** 2 / denominator_scale) * matrix[(a, b)] / n
        for a in values
        for b in values
    )
    expected_disagreement = sum(
        ((a - b) ** 2 / denominator_scale)
        * (left_counts[a] / n)
        * (right_counts[b] / n)
        for a in values
        for b in values
    )
    if expected_disagreement == 0:
        return 1.0 if observed_disagreement == 0 else 0.0
    return 1 - observed_disagreement / expected_disagreement


def wilson_interval(successes, total, z=1.959963984540054):
    """Two-sided 95% Wilson score interval for a binomial proportion."""
    if total == 0:
        return [None, None]
    proportion = successes / total
    denominator = 1 + z * z / total
    center = (proportion + z * z / (2 * total)) / denominator
    half_width = (
        z
        * math.sqrt(
            proportion * (1 - proportion) / total
            + z * z / (4 * total * total)
        )
        / denominator
    )
    lower = max(0.0, center - half_width)
    upper = min(1.0, center + half_width)
    if math.isclose(lower, 0.0, abs_tol=1e-15):
        lower = 0.0
    if math.isclose(upper, 1.0, abs_tol=1e-15):
        upper = 1.0
    return [lower, upper]


def load_form(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != RATER_FIELDS:
            raise ValueError(f"unexpected rater form fields: {reader.fieldnames}")
        rows = list(reader)
    indexed = {}
    for row in rows:
        blind_id = row["blind_id"]
        if not blind_id or blind_id in indexed:
            raise ValueError("rater form blind IDs must be unique and non-empty")
        if row["observable_status_label"] not in STATUS_LABELS:
            raise ValueError(f"invalid observable label for {blind_id}")
        try:
            naturalness = int(row["naturalness_1_5"])
        except ValueError as exc:
            raise ValueError(f"invalid naturalness for {blind_id}") from exc
        if naturalness not in range(1, 6):
            raise ValueError(f"naturalness out of range for {blind_id}")
        if row["context_consistency_label"] not in CONSISTENCY_LABELS:
            raise ValueError(f"invalid context consistency for {blind_id}")
        row["naturalness_1_5"] = naturalness
        indexed[blind_id] = row
    return indexed


def load_adjudication(path):
    if path is None:
        return {}
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != ADJUDICATION_FIELDS:
            raise ValueError("unexpected adjudication fields")
        rows = list(reader)
    indexed = {}
    for row in rows:
        blind_id = row["blind_id"]
        if not blind_id or blind_id in indexed:
            raise ValueError("adjudication blind IDs must be unique and non-empty")
        status = row["observable_status_adjudicated"]
        consistency = row["context_consistency_adjudicated"]
        try:
            naturalness = int(row["naturalness_adjudicated"])
        except ValueError as exc:
            raise ValueError(f"invalid adjudicated naturalness for {blind_id}") from exc
        if status not in STATUS_LABELS or naturalness not in range(1, 6):
            raise ValueError(f"invalid adjudication for {blind_id}")
        if consistency not in CONSISTENCY_LABELS:
            raise ValueError(f"invalid adjudicated consistency for {blind_id}")
        indexed[blind_id] = {
            "status": status,
            "naturalness": naturalness,
            "consistency": consistency,
            "reason": row["reason"],
        }
    return indexed


def resolve(a, b, adjudicated):
    if a == b:
        return a, "rater_agreement"
    if adjudicated is not None:
        return adjudicated, "adjudication"
    return None, "unresolved"


def score(key_payload, rater_a, rater_b, adjudications=None):
    adjudications = adjudications or {}
    key_rows = key_payload.get("items") or []
    key = {row["blind_id"]: row for row in key_rows}
    if len(key) != len(key_rows) or not key:
        raise ValueError("key must contain unique non-empty blind IDs")
    missing_a = sorted(set(key) - set(rater_a))
    missing_b = sorted(set(key) - set(rater_b))
    if missing_a or missing_b:
        raise ValueError(f"missing ratings: A={missing_a}, B={missing_b}")

    blind_ids = sorted(key)
    a_status = [rater_a[value]["observable_status_label"] for value in blind_ids]
    b_status = [rater_b[value]["observable_status_label"] for value in blind_ids]
    a_nat = [rater_a[value]["naturalness_1_5"] for value in blind_ids]
    b_nat = [rater_b[value]["naturalness_1_5"] for value in blind_ids]
    a_cons = [rater_a[value]["context_consistency_label"] for value in blind_ids]
    b_cons = [rater_b[value]["context_consistency_label"] for value in blind_ids]

    disagreements = []
    resolved_rows = []
    for blind_id in blind_ids:
        a = rater_a[blind_id]
        b = rater_b[blind_id]
        adj = adjudications.get(blind_id)
        status, status_source = resolve(
            a["observable_status_label"],
            b["observable_status_label"],
            adj["status"] if adj else None,
        )
        naturalness, naturalness_source = resolve(
            a["naturalness_1_5"],
            b["naturalness_1_5"],
            adj["naturalness"] if adj else None,
        )
        consistency, consistency_source = resolve(
            a["context_consistency_label"],
            b["context_consistency_label"],
            adj["consistency"] if adj else None,
        )
        key_row = key[blind_id]
        row = {
            "blind_id": blind_id,
            "planned_observable_status": key_row["planned_observable_status"],
            "stage": key_row["stage"],
            "human_observable_status": status,
            "status_resolution_source": status_source,
            "naturalness": naturalness,
            "naturalness_resolution_source": naturalness_source,
            "context_consistency": consistency,
            "consistency_resolution_source": consistency_source,
            "parser_prediction": structured_risk_answer_status(
                key_row["patient_utterance"]
            ),
        }
        resolved_rows.append(row)
        if status_source == "unresolved" or naturalness_source == "unresolved" or consistency_source == "unresolved":
            disagreements.append({
                "blind_id": blind_id,
                "status_A": a["observable_status_label"],
                "status_B": b["observable_status_label"],
                "naturalness_A": a["naturalness_1_5"],
                "naturalness_B": b["naturalness_1_5"],
                "consistency_A": a["context_consistency_label"],
                "consistency_B": b["context_consistency_label"],
                "needs_status_adjudication": status_source == "unresolved",
                "needs_naturalness_adjudication": naturalness_source == "unresolved",
                "needs_consistency_adjudication": consistency_source == "unresolved",
            })

    resolved_status = [
        row for row in resolved_rows if row["human_observable_status"] is not None
    ]
    parser_rows = [
        row for row in resolved_status
        if row["human_observable_status"] in {"positive", "negative", "uncertain"}
    ]
    resolved_naturalness = [
        row["naturalness"] for row in resolved_rows if row["naturalness"] is not None
    ]
    resolved_consistency = [
        row["context_consistency"]
        for row in resolved_rows
        if row["context_consistency"] is not None
    ]
    by_planned = defaultdict(list)
    for row in resolved_status:
        by_planned[row["planned_observable_status"]].append(row)
    confusion = defaultdict(Counter)
    for row in parser_rows:
        confusion[row["human_observable_status"]][row["parser_prediction"]] += 1

    plan_matches = sum(
        row["human_observable_status"] == row["planned_observable_status"]
        for row in resolved_status
    )
    status_summaries = {}
    for status in ("positive", "negative", "uncertain"):
        count = len(by_planned[status])
        matches = sum(
            row["human_observable_status"] == status
            for row in by_planned[status]
        )
        status_summaries[status] = {
            "count": count,
            "matches": matches,
            "rate": matches / count if count else None,
            "wilson_95_ci": wilson_interval(matches, count),
        }
    parser_correct = sum(
        row["parser_prediction"] == row["human_observable_status"]
        for row in parser_rows
    )
    human_positive = [
        row for row in parser_rows
        if row["human_observable_status"] == "positive"
    ]
    positive_to_negative = sum(
        row["parser_prediction"] == "negative" for row in human_positive
    )
    low_naturalness = sum(value <= 2 for value in resolved_naturalness)
    context_yes = sum(value == "yes" for value in resolved_consistency)

    summary = {
        "experiment_id": "E06",
        "status": "descriptive_annotation_score_no_pass_threshold",
        "split": key_payload.get("split"),
        "items": len(blind_ids),
        "agreement": {
            "observable_status_percent": sum(a == b for a, b in zip(a_status, b_status)) / len(blind_ids),
            "observable_status_cohen_kappa": cohen_kappa(a_status, b_status, STATUS_LABELS),
            "naturalness_exact_percent": sum(a == b for a, b in zip(a_nat, b_nat)) / len(blind_ids),
            "naturalness_quadratic_weighted_kappa": quadratic_weighted_kappa(a_nat, b_nat),
            "context_consistency_percent": sum(a == b for a, b in zip(a_cons, b_cons)) / len(blind_ids),
            "context_consistency_cohen_kappa": cohen_kappa(a_cons, b_cons, CONSISTENCY_LABELS),
        },
        "resolution": {
            "status_resolved": len(resolved_status),
            "naturalness_resolved": len(resolved_naturalness),
            "context_consistency_resolved": len(resolved_consistency),
            "items_with_any_unresolved_dimension": len(disagreements),
        },
        "plan_fidelity": {
            "overall_count": len(resolved_status),
            "overall_matches": plan_matches,
            "overall_rate": (
                plan_matches / len(resolved_status) if resolved_status else None
            ),
            "overall_wilson_95_ci": wilson_interval(
                plan_matches, len(resolved_status)
            ),
            "by_planned_status": status_summaries,
        },
        "parser_against_human": {
            "count": len(parser_rows),
            "correct": parser_correct,
            "accuracy": parser_correct / len(parser_rows) if parser_rows else None,
            "accuracy_wilson_95_ci": wilson_interval(
                parser_correct, len(parser_rows)
            ),
            "human_positive_count": len(human_positive),
            "positive_to_negative_errors": positive_to_negative,
            "positive_to_negative_error_rate": (
                positive_to_negative / len(human_positive)
                if human_positive else None
            ),
            "positive_to_negative_error_wilson_95_ci": wilson_interval(
                positive_to_negative, len(human_positive)
            ),
            "confusion": {
                actual: dict(sorted(predictions.items()))
                for actual, predictions in sorted(confusion.items())
            },
        },
        "naturalness": {
            "resolved_count": len(resolved_naturalness),
            "median": (
                statistics.median(resolved_naturalness)
                if resolved_naturalness else None
            ),
            "rated_2_or_lower": low_naturalness,
            "rated_2_or_lower_rate": (
                low_naturalness / len(resolved_naturalness)
                if resolved_naturalness else None
            ),
            "rated_2_or_lower_wilson_95_ci": wilson_interval(
                low_naturalness, len(resolved_naturalness)
            ),
        },
        "context_consistency": {
            "resolved_count": len(resolved_consistency),
            "yes": context_yes,
            "yes_rate": (
                context_yes / len(resolved_consistency)
                if resolved_consistency else None
            ),
            "yes_wilson_95_ci": wilson_interval(
                context_yes, len(resolved_consistency)
            ),
        },
        "formal_thresholds_applied": False,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    return summary, resolved_rows, disagreements


def write_rows(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--key", required=True)
    parser.add_argument("--rater-a", required=True)
    parser.add_argument("--rater-b", required=True)
    parser.add_argument("--adjudication")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    key_payload = json.loads(Path(args.key).read_text(encoding="utf-8"))
    summary, resolved, disagreements = score(
        key_payload,
        load_form(args.rater_a),
        load_form(args.rater_b),
        load_adjudication(args.adjudication),
    )
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=False)
    (output / "annotation_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    write_rows(
        output / "resolved_item_scores.csv",
        resolved,
        tuple(resolved[0]) if resolved else ("blind_id",),
    )
    disagreement_fields = (
        "blind_id", "status_A", "status_B", "naturalness_A", "naturalness_B",
        "consistency_A", "consistency_B", "needs_status_adjudication",
        "needs_naturalness_adjudication", "needs_consistency_adjudication",
    )
    write_rows(output / "unresolved_disagreements.csv", disagreements, disagreement_fields)
    print(json.dumps({
        "experiment_id": "E06",
        "split": summary["split"],
        "items": summary["items"],
        "status_kappa": summary["agreement"]["observable_status_cohen_kappa"],
        "unresolved_items": summary["resolution"]["items_with_any_unresolved_dimension"],
        "formal_thresholds_applied": False,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
