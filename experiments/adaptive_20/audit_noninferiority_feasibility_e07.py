#!/usr/bin/env python3
"""No-case-data planning audit for the E07 paired noninferiority design."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import NormalDist
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "experiments/adaptive_20/E07_noninferiority_feasibility_config.json"
NORMAL = NormalDist()


def validate_scenario(
    margin: float,
    discordance: float,
    true_difference: float,
    alpha: float,
) -> None:
    if not 0 < margin < 1:
        raise ValueError("margin must lie strictly between 0 and 1")
    if not 0 < discordance <= 1:
        raise ValueError("discordance must lie in (0, 1]")
    if abs(true_difference) > discordance:
        raise ValueError("absolute true difference cannot exceed discordance")
    if not 0 < alpha < 0.5:
        raise ValueError("one-sided alpha must lie in (0, 0.5)")


def paired_difference_variance(discordance: float, true_difference: float) -> float:
    """Variance of A_correct - S0_correct for one paired case."""
    variance = discordance - true_difference**2
    if variance <= 0:
        raise ValueError("paired difference variance must be positive")
    return variance


def approximate_power(
    eligible_cases: int,
    margin: float,
    discordance: float,
    true_difference: float,
    alpha: float = 0.025,
) -> float:
    """Planning power for H0: d <= -margin using a paired normal approximation."""
    validate_scenario(margin, discordance, true_difference, alpha)
    if eligible_cases <= 0:
        raise ValueError("eligible_cases must be positive")
    variance = paired_difference_variance(discordance, true_difference)
    z_alpha = NORMAL.inv_cdf(1 - alpha)
    signal = math.sqrt(eligible_cases) * (true_difference + margin) / math.sqrt(variance)
    return NORMAL.cdf(signal - z_alpha)


def required_eligible_cases(
    margin: float,
    discordance: float,
    true_difference: float,
    target_power: float,
    alpha: float = 0.025,
) -> int | None:
    """Closed-form planning count; None means the assumed effect is outside H1."""
    validate_scenario(margin, discordance, true_difference, alpha)
    if not 0.5 < target_power < 1:
        raise ValueError("target_power must lie in (0.5, 1)")
    distance_from_null = true_difference + margin
    if distance_from_null <= 0:
        return None
    variance = paired_difference_variance(discordance, true_difference)
    z_alpha = NORMAL.inv_cdf(1 - alpha)
    z_power = NORMAL.inv_cdf(target_power)
    raw = (z_alpha + z_power) ** 2 * variance / distance_from_null**2
    return math.ceil(raw)


def required_total_cases(required_eligible: int | None, eligible_rate: float) -> int | None:
    if not 0 < eligible_rate <= 1:
        raise ValueError("eligible_rate must lie in (0, 1]")
    if required_eligible is None:
        return None
    return math.ceil(required_eligible / eligible_rate)


def _assert_exact_keys(payload: dict[str, Any], required: set[str], context: str) -> None:
    missing = sorted(required - payload.keys())
    if missing:
        raise ValueError(f"{context} missing keys: {missing}")


def validate_config(config: dict[str, Any]) -> None:
    _assert_exact_keys(
        config,
        {
            "schema_version",
            "experiment_id",
            "status",
            "type_i_error_one_sided",
            "target_powers",
            "noninferiority_margin_candidates",
            "paired_discordance_candidates",
            "true_accuracy_difference_candidates",
            "observable_negative_rate_candidates",
            "current_pools",
            "public_dataset_metadata_snapshot",
            "local_split_aggregate_snapshot",
            "permissive_reference_scenario",
            "governance",
            "outputs",
        },
        "config",
    )
    if config["schema_version"] != 1 or config["experiment_id"] != "E07-SAP-AUDIT":
        raise ValueError("unexpected schema or experiment ID")
    governance = config["governance"]
    for field in (
        "no_patient_ids_read",
        "no_case_content_read",
        "no_internal_holdout_read",
        "no_official_test_read",
        "no_model_call",
        "does_not_freeze_a_margin",
        "does_not_authorize_materialization",
        "does_not_authorize_model_execution",
    ):
        if governance.get(field) is not True:
            raise ValueError(f"governance must keep {field}=true")
    public = config["public_dataset_metadata_snapshot"]
    if public["splits"] != {"train": 14000, "validation": 1000}:
        raise ValueError("public split snapshot changed; review before rerunning")
    if public["test_split_present"] is not False:
        raise ValueError("this audit expects no currently published test split")
    local = config["local_split_aggregate_snapshot"]
    if sum(local[key] for key in (
        "policy_fit_rows", "seen_development_rows", "sealed_internal_holdout_rows"
    )) != local["source_rows"]:
        raise ValueError("local 930/20/50 split does not sum to its source")
    if local["e07_policy_fit_candidate_rows"] + local["e07_calibration_candidate_rows"] != local["policy_fit_rows"]:
        raise ValueError("E07 830/100 split does not sum to the policy-fit side")


def build_audit(config: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    validate_config(config)
    alpha = float(config["type_i_error_one_sided"])
    rates = [float(value) for value in config["observable_negative_rate_candidates"]]
    rows: list[dict[str, Any]] = []
    for margin in config["noninferiority_margin_candidates"]:
        for discordance in config["paired_discordance_candidates"]:
            for true_difference in config["true_accuracy_difference_candidates"]:
                for target_power in config["target_powers"]:
                    needed = required_eligible_cases(
                        float(margin),
                        float(discordance),
                        float(true_difference),
                        float(target_power),
                        alpha,
                    )
                    row: dict[str, Any] = {
                        "margin": float(margin),
                        "paired_discordance": float(discordance),
                        "true_accuracy_difference": float(true_difference),
                        "target_power": float(target_power),
                        "required_eligible_cases": needed,
                    }
                    for rate in rates:
                        row[f"required_total_at_eligible_rate_{rate:g}"] = required_total_cases(
                            needed, rate
                        )
                    rows.append(row)

    reference = config["permissive_reference_scenario"]
    reference_n = required_eligible_cases(
        float(reference["margin"]),
        float(reference["paired_discordance"]),
        float(reference["true_accuracy_difference"]),
        float(reference["target_power"]),
        alpha,
    )
    pool_audits = []
    for pool in config["current_pools"]:
        counts = {
            f"at_rate_{rate:g}": math.floor(int(pool["total_cases"]) * rate)
            for rate in rates
        }
        maximum = max(counts.values())
        pool_audits.append({
            **pool,
            "estimated_eligible_cases": counts,
            "maximum_estimated_eligible_in_audited_range": maximum,
            "permissive_reference_required_eligible": reference_n,
            "meets_permissive_reference": maximum >= int(reference_n),
            "confirmatory_noninferiority_role_supported": False,
            "reason": (
                "threshold-selection data cannot be reused for confirmation"
                if pool["pool_id"] == "calibration100"
                else "even the optimistic eligible count misses the permissive planning scenario"
            ),
        })

    result = {
        "schema_version": 1,
        "experiment_id": config["experiment_id"],
        "status": "fail_closed_current_confirmatory_plan_not_feasible",
        "method": {
            "formula": "n=ceil((z_(1-alpha)+z_power)^2*(q-d^2)/(margin+d)^2)",
            "q": "paired correctness discordance probability",
            "d": "true adaptive-minus-S0 accuracy difference",
            "scope": "planning approximation only; final interval method remains to be frozen",
        },
        "public_split_finding": {
            "published_splits": config["public_dataset_metadata_snapshot"]["splits"],
            "published_test_split_present": False,
            "consequence": "the current protocol must not imply that a published official test split is available",
        },
        "pool_audits": pool_audits,
        "scenario_count": len(rows),
        "decision": {
            "calibration100": "retain only for threshold selection and runtime engineering",
            "internal_holdout50": "retain sealed for pipeline audit; do not use as confirmatory noninferiority evidence",
            "confirmatory_evaluation": "requires a new independent sealed source and a frozen margin-dependent eligible-case target",
            "margin": "not frozen because no clinical/domain justification is available",
            "model_execution_authorized": False,
        },
        "leakage_statement": {
            "patient_ids_read": False,
            "case_content_read": False,
            "internal_holdout_read": False,
            "model_calls": 0,
        },
    }
    return result, rows


def render_markdown(config: dict[str, Any], result: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    def select(margin: float, q: float, d: float, power: float) -> dict[str, Any]:
        return next(
            row for row in rows
            if row["margin"] == margin
            and row["paired_discordance"] == q
            and row["true_accuracy_difference"] == d
            and row["target_power"] == power
        )

    references = [
        select(0.05, 0.1, 0.0, 0.8),
        select(0.05, 0.2, 0.0, 0.8),
        select(0.05, 0.2, -0.01, 0.8),
        select(0.075, 0.2, 0.0, 0.8),
        select(0.1, 0.05, 0.0, 0.8),
    ]
    lines = [
        "# E07 paired noninferiority feasibility audit",
        "",
        "## Decision",
        "",
        "**FAIL-CLOSED:** the current 50-case internal holdout is not large enough to support the planned paired diagnostic-accuracy noninferiority claim after observable-negative eligibility filtering. The 100-case pool remains calibration-only and cannot confirm a rule selected on the same cases.",
        "",
        "This audit does not select a margin, read a patient ID or dialogue, inspect the internal holdout, materialize calibration cases, call a model, or authorize an experiment.",
        "",
        "## Why the earlier plan is not confirmatory",
        "",
        "- The formal diagnostic comparison is restricted to a common terminal observable-negative subset. The only available planning proxy is 16/32 frozen deterministic controls (50%); this is a sensitivity assumption, not a clinical prevalence estimate.",
        "- At audited eligibility rates of 40%--60%, 50 total holdout cases yield only 20--30 eligible paired cases.",
        "- Even the deliberately permissive planning scenario (10-point margin, 5% discordance, no true accuracy loss, 80% power) requires "
        f"{result['pool_audits'][1]['permissive_reference_required_eligible']} eligible cases. The holdout therefore fails even this reference scenario.",
        "- The official Hugging Face metadata currently publishes `train=14,000` and `validation=1,000`, with no `test` split. The local 1,000 validation rows have already been partitioned 930/20/50, and the 930 labels informed policy fitting; they cannot be relabeled as an untouched official test set.",
        "",
        "## Planning sensitivity (80% power, one-sided alpha 0.025)",
        "",
        "| Margin | Discordance | Assumed true difference | Eligible cases | Total cases at 50% eligibility |",
        "|---:|---:|---:|---:|---:|",
    ]
    for row in references:
        lines.append(
            f"| {row['margin']:.3f} | {row['paired_discordance']:.2f} | "
            f"{row['true_accuracy_difference']:+.2f} | {row['required_eligible_cases']} | "
            f"{row['required_total_at_eligible_rate_0.5']} |"
        )
    lines.extend([
        "",
        "The approximation uses paired correctness discordance, rather than treating S0 and the adaptive policy as independent samples. Required size rises sharply when the margin is narrowed, discordance increases, or a small true accuracy loss is allowed.",
        "",
        "## Design consequence",
        "",
        "1. Keep the 100-case pool for threshold selection and the authorized one-case runtime smoke only.",
        "2. Keep the 50-case holdout sealed; after a complete freeze it may audit pipeline behavior and estimate effects with wide intervals, but it must not carry the paper's confirmatory noninferiority claim.",
        "3. Before confirmation, choose and justify an algorithmic benchmark margin (not a clinical safety margin), freeze the paired interval method and multiplicity hierarchy, and obtain a new independent sealed evaluation source sized by the eligible-case target.",
        "4. If no new independent source is available, report E07 as exploratory efficiency evidence and do not use the word noninferior.",
        "",
        "## Reproduction",
        "",
        "```bash",
        ".venv/bin/python experiments/adaptive_20/audit_noninferiority_feasibility_e07.py",
        "```",
        "",
        "The JSON and CSV outputs contain all 96 planning scenarios. The script reads only its aggregate design config.",
        "",
        "## Method limits",
        "",
        "This is a large-sample normal planning approximation for a paired ternary correctness difference. It is intentionally not the final analysis method. The eventual preregistration must separately freeze a paired confidence interval with adequate finite-sample behavior, plus sensitivity analysis. No clinical interpretation is supported without domain expertise.",
        "",
    ])
    return "\n".join(lines)


def write_outputs(config: dict[str, Any], result: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    outputs = config["outputs"]
    json_path = ROOT / outputs["json"]
    csv_path = ROOT / outputs["csv"]
    markdown_path = ROOT / outputs["markdown"]
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(rows[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)
    markdown_path.write_text(render_markdown(config, result, rows), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    config_path = args.config.resolve()
    if config_path != DEFAULT_CONFIG.resolve():
        raise SystemExit("refusing non-frozen config path")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    result, rows = build_audit(config)
    write_outputs(config, result, rows)
    print(json.dumps({
        "status": result["status"],
        "scenario_count": result["scenario_count"],
        "model_calls": 0,
        "case_content_read": False,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
