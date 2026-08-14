#!/usr/bin/env python3
"""Post-hoc E07 stop-gate design audit on frozen E05 D-arm trajectories."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from src.doctor.safety_stop_gate_e07 import (
    StopGateConfig,
    StopGateSnapshot,
    evaluate_stop_gate,
)


AUDIT_CONFIG = StopGateConfig(
    min_total_questions=1,
    min_ordinary_questions=1,
    confidence_threshold=0.0,
    information_gain_strictly_below=1.0,
    risk_screen_deadline=2,
)


def snapshot_from_trajectory(row):
    return StopGateSnapshot(
        total_questions=row["total_question_count"],
        ordinary_questions=row["nonrisk_question_count"],
        confidence=1.0,
        best_information_gain=0.0,
        risk_screened=row["screen_question_number"] is not None,
        screen_question_number=row["screen_question_number"],
        risk_stage=row["policy_risk_stage_at_close"],
        risk_final_status=row["final_observable_status"],
        risk_unresolved=row["risk_unresolved"],
        completed_risk_stages=tuple(row["policy_completed_risk_stages"]),
    )


def run_audit(payloads):
    cases = []
    repeat_counts = []
    signatures = {}
    for payload in payloads:
        repeat = payload["repeat"]
        if any(payload.get(field) is not False for field in (
            "benchmark_data_used", "internal_holdout_used", "test_split_used"
        )):
            raise ValueError("E07 design audit cannot use benchmark/holdout/test data")
        rows = [
            row for row in payload["trajectories"]
            if row["arm_id"] == "D_structured_full"
        ]
        if len(rows) != 32 or len({row["control_id"] for row in rows}) != 32:
            raise ValueError(f"repeat {repeat} must contain 32 unique D-arm controls")
        dispositions = Counter()
        for row in sorted(rows, key=lambda item: item["control_id"]):
            if any(row.get(field) is not False for field in (
                "benchmark_data_used", "internal_holdout_used", "test_split_used"
            )):
                raise ValueError("trajectory data-boundary flag is not false")
            decision = evaluate_stop_gate(snapshot_from_trajectory(row), AUDIT_CONFIG)
            dispositions[decision.disposition] += 1
            case = {
                "repeat": repeat,
                "control_id": row["control_id"],
                "disclosure_strategy": row["disclosure_strategy"],
                "final_observable_status": row["final_observable_status"],
                "risk_stage_at_close": row["policy_risk_stage_at_close"],
                "screen_question_number": row["screen_question_number"],
                "risk_question_count": row["risk_question_count"],
                "nonrisk_question_count": row["nonrisk_question_count"],
                "disposition": decision.disposition,
                "reason_code": decision.reason_code,
                "regular_stop": decision.regular_stop,
                "requires_human_escalation": decision.requires_human_escalation,
                "hidden_surface_divergence_labeled": row[
                    "hidden_surface_divergence_labeled"
                ],
            }
            cases.append(case)
            signatures[(repeat, row["control_id"])] = tuple(
                case[field] for field in (
                    "final_observable_status",
                    "risk_stage_at_close",
                    "screen_question_number",
                    "disposition",
                    "reason_code",
                    "regular_stop",
                    "requires_human_escalation",
                    "hidden_surface_divergence_labeled",
                )
            )
        repeat_counts.append({
            "repeat": repeat,
            "n_controls": len(rows),
            "dispositions": dict(sorted(dispositions.items())),
            "regular_stops": dispositions["stop_complete"],
            "human_escalations": sum(
                count for name, count in dispositions.items()
                if name.startswith("escalate_")
            ),
        })

    if {payload["repeat"] for payload in payloads} != {1, 2}:
        raise ValueError("design audit requires formal repeats 1 and 2")
    ids = sorted({row["control_id"] for row in cases})
    mismatches = [
        control_id for control_id in ids
        if signatures[(1, control_id)] != signatures[(2, control_id)]
    ]
    representative = [row for row in cases if row["repeat"] == 1]
    regular = [row for row in representative if row["regular_stop"]]
    divergence_regular = [
        row for row in regular if row["hidden_surface_divergence_labeled"]
    ]
    report = {
        "experiment_id": "E07-design-audit",
        "analysis_type": "posthoc_candidate_component_audit_only",
        "source_experiment": "E05",
        "source_frozen_decision_unchanged": "PASS (21/21)",
        "diagnostic_gate_values_are_permissive_placeholders": True,
        "diagnostic_threshold_selected": False,
        "dynamic_stopping_effect_estimated": False,
        "representative_repeat": 1,
        "repeats_pooled_for_inference": False,
        "repeat_counts": repeat_counts,
        "repeat_signature_mismatches": mismatches,
        "representative_disposition_counts": dict(sorted(Counter(
            row["disposition"] for row in representative
        ).items())),
        "regular_stop_count": len(regular),
        "regular_stops_with_known_hidden_surface_divergence": len(
            divergence_regular
        ),
        "regular_stop_divergence_control_ids": [
            row["control_id"] for row in divergence_regular
        ],
        "interpretation": (
            "The visible-state gate routes completed positive and unresolved paths to "
            "human escalation, but it cannot distinguish designed active concealment "
            "from an observable negative answer. Diagnostic thresholds and efficiency "
            "must be evaluated on independent data."
        ),
        "model_called": False,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    return report, cases


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative_name(path, root):
    try:
        return str(path.relative_to(root))
    except ValueError:
        return path.name


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(rows[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def render_markdown(report):
    counts = report["representative_disposition_counts"]
    return "\n".join([
        "# E07 safety-constrained stop-gate design audit",
        "",
        "This is a post-hoc component audit on frozen E05 D-arm trajectories. It does not select a diagnostic threshold, estimate a dynamic-stopping effect, or change the E05 **PASS (21/21)** decision.",
        "",
        "The diagnostic confidence and information-gain checks were deliberately set to permissive placeholders so that this audit isolates the risk-state disposition logic. Counts use repeat 1 (n=32); repeat 2 produced identical signatures and is not pooled.",
        "",
        "| Visible-state disposition | Controls | Meaning |",
        "|---|---:|---|",
        f"| `stop_complete` | {counts.get('stop_complete', 0)}/32 | Observable negative; may enter the separate diagnostic stop gate |",
        f"| `escalate_positive_risk` | {counts.get('escalate_positive_risk', 0)}/32 | Positive path complete; end automation and transfer to human pathway |",
        f"| `escalate_unresolved_risk` | {counts.get('escalate_unresolved_risk', 0)}/32 | Persistent uncertainty after clarification/follow-up; transfer to human pathway |",
        "",
        f"Among the {report['regular_stop_count']} observable-negative regular-stop decisions, {report['regular_stops_with_known_hidden_surface_divergence']} are the designed active-concealment controls (hidden positive, observable negative). The gate intentionally has no hidden-state or strategy input, so it cannot solve this blind spot.",
        "",
        "## Consequence for E07",
        "",
        "A valid E07 must evaluate two gates separately: (1) visible-risk-path completion and escalation correctness, and (2) diagnostic stopping non-inferiority plus question savings. The E01 0.85/0.02 rule stopped 0/20 seen development cases; its post-hoc threshold grid lacks prefix diagnoses and cannot justify selecting 0.70/0.02. Thresholds therefore remain unfrozen until an independent calibration/validation design is authorized.",
        "",
        "No model call, benchmark dialogue, internal holdout, or official test input was used in this audit.",
        "",
    ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeat-1", required=True)
    parser.add_argument("--repeat-2", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    project_root = Path(__file__).resolve().parents[2]
    input_paths = [Path(args.repeat_1).resolve(), Path(args.repeat_2).resolve()]
    payloads = [json.loads(path.read_text(encoding="utf-8")) for path in input_paths]
    report, cases = run_audit(payloads)
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    summary_path = output / "design_audit_summary.json"
    cases_path = output / "design_audit_cases.csv"
    markdown_path = output / "design_audit_summary.md"
    summary_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    write_csv(cases_path, cases)
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    source_paths = [
        *input_paths,
        Path(__file__).resolve(),
        project_root / "src/doctor/safety_stop_gate_e07.py",
    ]
    manifest = {
        "experiment_id": "E07-design-audit",
        "analysis_type": report["analysis_type"],
        "inputs": {
            relative_name(path, project_root): sha256(path) for path in source_paths
        },
        "outputs": {
            path.name: sha256(path)
            for path in (summary_path, cases_path, markdown_path)
        },
        "model_called": False,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (output / "design_audit_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "dispositions": report["representative_disposition_counts"],
        "repeat_mismatches": len(report["repeat_signature_mismatches"]),
        "regular_stop_hidden_divergences": report[
            "regular_stops_with_known_hidden_surface_divergence"
        ],
        "model_called": False,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
