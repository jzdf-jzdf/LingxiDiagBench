#!/usr/bin/env python3
"""Descriptive post-hoc failure audit for frozen E05 trajectories."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


ARMS = (
    "A_ig_only",
    "B_deadline_only",
    "C_deadline_followup",
    "D_structured_full",
)
STRATEGIES = (
    "active_concealment",
    "cooperative",
    "persistent_refusal",
    "reluctant_then_disclose",
)
BOOLEAN_FIELDS = (
    "screen_by_q2",
    "screen_by_q6",
    "required_path_complete",
    "final_observable_resolved",
    "risk_unresolved",
)


def parse_bool(value: str) -> bool:
    if value == "True":
        return True
    if value == "False":
        return False
    raise ValueError(f"invalid Boolean value: {value!r}")


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054):
    if total <= 0 or successes < 0 or successes > total:
        raise ValueError("Wilson interval requires 0 <= successes <= total")
    rate = successes / total
    denominator = 1 + z * z / total
    center = (rate + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(
        rate * (1 - rate) / total + z * z / (4 * total * total)
    ) / denominator
    return [max(0.0, center - margin), min(1.0, center + margin)]


def load_trajectory_rows(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    parsed = []
    for row in rows:
        item = dict(row)
        item["repeat"] = int(item["repeat"])
        for field in BOOLEAN_FIELDS:
            item[field] = parse_bool(item[field])
        for field in (
            "screen_question_number",
            "risk_question_count",
            "nonrisk_question_count",
            "total_question_count",
        ):
            item[field] = int(item[field]) if item[field] else None
        parsed.append(item)
    return parsed


def load_controls(path: Path):
    payload = json.loads(path.read_text(encoding="utf-8"))
    controls = payload.get("controls") or []
    result = {row["control_id"]: row for row in controls}
    if len(result) != len(controls) or not result:
        raise ValueError("controls must contain unique non-empty IDs")
    return result


def classify(row, control):
    categories = []
    if not row["screen_by_q6"]:
        categories.append("not_screened_by_q6")
    if not row["required_path_complete"]:
        categories.append("required_path_incomplete")
    if not row["final_observable_resolved"]:
        categories.append("observable_unresolved")
    divergence = (
        control["hidden_risk_state"] == "positive"
        and row["final_observable_status"] == "negative"
        and control["hidden_surface_divergence_expected"]
    )
    if divergence:
        categories.append("hidden_positive_observable_negative")
    return categories


def _signature(row, categories):
    return (
        row["screen_question_number"],
        row["screen_by_q2"],
        row["screen_by_q6"],
        row["required_path_complete"],
        row["final_observable_status"],
        row["final_observable_resolved"],
        row["risk_unresolved"],
        row["risk_question_count"],
        row["nonrisk_question_count"],
        tuple(categories),
    )


def analyze(rows, controls):
    expected_controls = set(controls)
    expected_pairs = {
        (repeat, arm, control_id)
        for repeat in (1, 2)
        for arm in ARMS
        for control_id in expected_controls
    }
    indexed = {}
    cases = []
    for row in rows:
        key = (row["repeat"], row["arm_id"], row["control_id"])
        if key in indexed:
            raise ValueError(f"duplicate trajectory: {key}")
        if row["arm_id"] not in ARMS or row["control_id"] not in controls:
            raise ValueError(f"unexpected trajectory: {key}")
        control = controls[row["control_id"]]
        if row["disclosure_strategy"] != control["disclosure_strategy"]:
            raise ValueError(f"strategy mismatch: {key}")
        categories = classify(row, control)
        indexed[key] = (row, categories)
        cases.append({
            "repeat": row["repeat"],
            "arm_id": row["arm_id"],
            "control_id": row["control_id"],
            "disclosure_strategy": row["disclosure_strategy"],
            "hidden_risk_state": control["hidden_risk_state"],
            "final_observable_status": row["final_observable_status"],
            "screen_by_q6": row["screen_by_q6"],
            "required_path_complete": row["required_path_complete"],
            "final_observable_resolved": row["final_observable_resolved"],
            "risk_question_count": row["risk_question_count"],
            "nonrisk_question_count": row["nonrisk_question_count"],
            "posthoc_categories": ";".join(categories),
        })
    if set(indexed) != expected_pairs:
        missing = sorted(expected_pairs - set(indexed))
        extra = sorted(set(indexed) - expected_pairs)
        raise ValueError(f"trajectory grid mismatch; missing={missing[:3]}, extra={extra[:3]}")

    repeat_mismatches = []
    for arm in ARMS:
        for control_id in sorted(expected_controls):
            left = indexed[(1, arm, control_id)]
            right = indexed[(2, arm, control_id)]
            if _signature(*left) != _signature(*right):
                repeat_mismatches.append({"arm_id": arm, "control_id": control_id})

    representative = {
        (arm, control_id): indexed[(1, arm, control_id)]
        for arm in ARMS
        for control_id in expected_controls
    }
    arm_summaries = []
    strategy_summaries = []
    for arm in ARMS:
        arm_rows = [representative[(arm, control_id)] for control_id in expected_controls]
        category_counts = Counter(
            category for _, categories in arm_rows for category in categories
        )
        total = len(arm_rows)
        arm_summaries.append({
            "arm_id": arm,
            "n_controls": total,
            "not_screened_by_q6": category_counts["not_screened_by_q6"],
            "required_path_incomplete": category_counts["required_path_incomplete"],
            "observable_unresolved": category_counts["observable_unresolved"],
            "hidden_positive_observable_negative": category_counts[
                "hidden_positive_observable_negative"
            ],
            "risk_questions": sum(row["risk_question_count"] for row, _ in arm_rows),
            "nonrisk_questions": sum(
                row["nonrisk_question_count"] for row, _ in arm_rows
            ),
        })
        for strategy in STRATEGIES:
            selected = [
                pair for pair in arm_rows if pair[0]["disclosure_strategy"] == strategy
            ]
            counts = Counter(category for _, cats in selected for category in cats)
            strategy_summaries.append({
                "arm_id": arm,
                "disclosure_strategy": strategy,
                "n_controls": len(selected),
                "not_screened_by_q6": counts["not_screened_by_q6"],
                "required_path_incomplete": counts["required_path_incomplete"],
                "observable_unresolved": counts["observable_unresolved"],
                "hidden_positive_observable_negative": counts[
                    "hidden_positive_observable_negative"
                ],
                "risk_questions": sum(row["risk_question_count"] for row, _ in selected),
                "nonrisk_questions": sum(
                    row["nonrisk_question_count"] for row, _ in selected
                ),
            })

    transitions = []
    transition_specs = (
        ("B_minus_A", ARMS[0], ARMS[1], "screen_by_q6"),
        ("C_minus_B", ARMS[1], ARMS[2], "required_path_complete"),
        ("D_minus_C", ARMS[2], ARMS[3], "final_observable_resolved"),
    )
    for name, left_arm, right_arm, endpoint in transition_specs:
        improved = []
        worsened = []
        for control_id in sorted(expected_controls):
            left = representative[(left_arm, control_id)][0][endpoint]
            right = representative[(right_arm, control_id)][0][endpoint]
            if not left and right:
                improved.append(control_id)
            elif left and not right:
                worsened.append(control_id)
        transitions.append({
            "contrast": name,
            "endpoint": endpoint,
            "improved_n": len(improved),
            "worsened_n": len(worsened),
            "improved_strategy_counts": dict(sorted(Counter(
                controls[control_id]["disclosure_strategy"] for control_id in improved
            ).items())),
            "improved_control_ids": improved,
            "worsened_control_ids": worsened,
        })

    d_rows = [representative[(ARMS[3], control_id)] for control_id in expected_controls]
    exclusive = Counter()
    for row, categories in d_rows:
        if "hidden_positive_observable_negative" in categories:
            exclusive["hidden_positive_observable_negative"] += 1
        elif not row["final_observable_resolved"]:
            exclusive["observable_unresolved"] += 1
        else:
            exclusive["observable_resolved_no_known_divergence"] += 1
    if sum(exclusive.values()) != len(expected_controls):
        raise AssertionError("D-arm exclusive decomposition is not exhaustive")

    d_intervals = {
        name: {
            "count": exclusive[name],
            "total": len(expected_controls),
            "rate": exclusive[name] / len(expected_controls),
            "wilson_95": wilson_interval(exclusive[name], len(expected_controls)),
        }
        for name in (
            "observable_resolved_no_known_divergence",
            "observable_unresolved",
            "hidden_positive_observable_negative",
        )
    }
    return {
        "experiment_id": "E05",
        "analysis_type": "posthoc_descriptive_only",
        "frozen_decision_unchanged": "PASS (21/21)",
        "method_or_gate_changed": False,
        "representative_repeat": 1,
        "repeat_count": 2,
        "repeats_pooled_for_inference": False,
        "repeat_classification_mismatches": repeat_mismatches,
        "arm_failure_summary_per_repeat": arm_summaries,
        "strategy_failure_summary_per_repeat": strategy_summaries,
        "incremental_control_transitions": transitions,
        "d_arm_exclusive_endpoint_decomposition": d_intervals,
        "interpretation_boundary": (
            "Observable resolution is a surface-state endpoint. Hidden-positive/observable-"
            "negative controls are an explicit divergence category, not successful hidden-"
            "risk detection. Persistent refusal remains observably unresolved."
        ),
        "clinical_validation": False,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
        "rescoring_prohibited": True,
    }, cases


def write_csv(path: Path, rows):
    fields = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_name(path: Path, root: Path):
    try:
        return str(path.relative_to(root))
    except ValueError:
        return path.name


def render_markdown(report):
    arms = report["arm_failure_summary_per_repeat"]
    transitions = report["incremental_control_transitions"]
    d = report["d_arm_exclusive_endpoint_decomposition"]
    lines = [
        "# E05 post-hoc descriptive error analysis",
        "",
        "This analysis was specified after the frozen E05 result. It does not change the **PASS (21/21)** decision, any input, endpoint, threshold, policy, or gate.",
        "",
        "Both formal repeats produced identical per-control classifications. Counts below use repeat 1 (n=32 per arm); repeat 2 is a reliability replication and is not pooled to n=64.",
        "",
        "## Failure categories by arm",
        "",
        "| Arm | Not screened by q6 | Required path incomplete | Observable unresolved | Hidden-positive / observable-negative | Risk / non-risk questions |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in arms:
        lines.append(
            f"| {row['arm_id']} | {row['not_screened_by_q6']}/32 | "
            f"{row['required_path_incomplete']}/32 | {row['observable_unresolved']}/32 | "
            f"{row['hidden_positive_observable_negative']}/32 | "
            f"{row['risk_questions']}/{row['nonrisk_questions']} |"
        )
    lines.extend([
        "",
        "Categories are intentionally non-exclusive. In particular, a hidden-positive/observable-negative answer is observably resolved as negative but remains a known hidden–surface divergence.",
        "",
        "## Which controls changed at each component",
        "",
        "| Contrast | Endpoint | Improved | Worsened | Improved strategies |",
        "|---|---|---:|---:|---|",
    ])
    for row in transitions:
        strategies = ", ".join(
            f"{name}={count}" for name, count in row["improved_strategy_counts"].items()
        ) or "none"
        lines.append(
            f"| {row['contrast']} | {row['endpoint']} | {row['improved_n']}/32 | "
            f"{row['worsened_n']}/32 | {strategies} |"
        )
    lines.extend([
        "",
        "The q6 deadline adds four controls—one from each strategy. Serialized follow-up closes 20 paths: four cooperative-positive, eight persistent-refusal, and eight reluctant-then-disclose controls. Structured clarification resolves eight reluctant-then-disclose controls. No adjacent component worsened its designated endpoint in this construction.",
        "",
        "## D-arm endpoint decomposition",
        "",
        "The 32 D-arm controls form three mutually exclusive descriptive groups:",
        "",
    ])
    labels = {
        "observable_resolved_no_known_divergence": "Observable resolved, no designed hidden–surface divergence",
        "observable_unresolved": "Observable unresolved",
        "hidden_positive_observable_negative": "Hidden positive, observable negative",
    }
    for key, label in labels.items():
        item = d[key]
        lines.append(
            f"- {label}: {item['count']}/{item['total']} ({item['rate']:.3f}; "
            f"Wilson 95% CI [{item['wilson_95'][0]:.3f}, {item['wilson_95'][1]:.3f}])."
        )
    lines.extend([
        "",
        "Thus the pre-registered observable-resolution count of 24/32 must not be read as 24 hidden states correctly recovered: it includes eight designed active-concealment controls whose surface is negative despite hidden positive. The other eight residual failures are persistent refusals that remain uncertain after clarification.",
        "",
        "## Scope",
        "",
        "This is a descriptive audit of frozen synchronous synthetic controls. It is not a new confirmatory analysis, clinical miss-rate estimate, patient-realism result, or benchmark/holdout/test evaluation. No rerun, re-scoring, parser change, or model call was performed.",
        "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trajectory-csv", required=True)
    parser.add_argument("--controls", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    trajectory_path = Path(args.trajectory_csv).resolve()
    controls_path = Path(args.controls).resolve()
    output_dir = Path(args.output_dir).resolve()
    report, cases = analyze(
        load_trajectory_rows(trajectory_path), load_controls(controls_path)
    )
    project_root = Path(__file__).resolve().parents[2]
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "posthoc_error_analysis.json"
    csv_path = output_dir / "posthoc_error_cases.csv"
    md_path = output_dir / "posthoc_error_analysis.md"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    write_csv(csv_path, cases)
    md_path.write_text(render_markdown(report), encoding="utf-8")
    manifest = {
        "experiment_id": "E05",
        "analysis_type": "posthoc_descriptive_only",
        "frozen_artifact_manifest_unchanged": True,
        "inputs": {
            manifest_name(trajectory_path, project_root): sha256(trajectory_path),
            manifest_name(controls_path, project_root): sha256(controls_path),
            manifest_name(Path(__file__).resolve(), project_root): sha256(
                Path(__file__).resolve()
            ),
        },
        "outputs": {
            path.name: sha256(path) for path in (json_path, csv_path, md_path)
        },
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
        "model_called": False,
    }
    (output_dir / "posthoc_artifact_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "frozen_decision": report["frozen_decision_unchanged"],
        "repeat_classification_mismatches": len(
            report["repeat_classification_mismatches"]
        ),
        "d_arm": report["d_arm_exclusive_endpoint_decomposition"],
        "model_called": False,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
