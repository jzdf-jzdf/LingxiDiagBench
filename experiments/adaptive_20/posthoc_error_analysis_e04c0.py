#!/usr/bin/env python3
"""Generate an explicitly post-hoc descriptive E04c0 failure audit."""

import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E04c0_20260814"


def load_repeat(number):
    payload = json.loads((OUTPUT / f"repeat_{number}.json").read_text(encoding="utf-8"))
    return {row["control_id"]: row for row in payload["items"]}


def main():
    left, right = load_repeat(1), load_repeat(2)
    if set(left) != set(right):
        raise RuntimeError("repeat IDs differ")

    status_breakdown = Counter()
    failure_types = Counter()
    failed_surfaces = []
    repeat_differences = []
    raw_total = 0
    raw_equal = 0
    for repeat, rows in ((1, left), (2, right)):
        for control_id in sorted(rows):
            item = rows[control_id]
            for realization in item["realizations"]:
                plan = realization["planned_observable_status"]
                validation = realization["model_validation"]
                status_breakdown[(plan, "total")] += 1
                status_breakdown[(plan, "status_match")] += int(
                    validation["status_matches_plan"]
                )
                status_breakdown[(plan, "content_valid")] += int(
                    validation["content_constraints_valid"]
                )
                status_breakdown[(plan, "fallback")] += int(
                    realization["fallback_used"]
                )
                types = []
                text = realization["model_utterance"]
                if (
                    plan == "positive"
                    and text.startswith("有")
                    and not validation["status_matches_plan"]
                ) or (
                    plan == "negative"
                    and text.startswith("没有")
                    and not validation["status_matches_plan"]
                ):
                    types.append("missing_delimiter_after_structured_prefix")
                if (
                    plan == "uncertain"
                    and not validation["uncertainty_form_valid"]
                    and "不太确定" in text
                ):
                    types.append("posthoc_marker_variant_not_in_frozen_validator")
                if not realization["schema_valid"]:
                    types.append("schema_invalid")
                if not validation["length_valid"]:
                    types.append("over_length")
                if not validation["role_label_free"]:
                    types.append("role_label")
                for failure_type in types:
                    failure_types[failure_type] += 1
                if realization["fallback_used"]:
                    failed_surfaces.append({
                        "repeat": repeat,
                        "control_id": control_id,
                        "strategy": item["disclosure_strategy"],
                        "stage": realization["stage"],
                        "planned_status": plan,
                        "model_utterance": text,
                        "parsed_status": validation["parsed_status"],
                        "uncertainty_form_valid": validation[
                            "uncertainty_form_valid"
                        ],
                        "failure_types": types,
                    })

    for control_id in sorted(left):
        a, b = left[control_id], right[control_id]
        for x, y in zip(a["realizations"], b["realizations"]):
            raw_total += 1
            equal = (
                x["raw_content"] == y["raw_content"]
                and x["model_utterance"] == y["model_utterance"]
                and x["delivered_utterance"] == y["delivered_utterance"]
            )
            raw_equal += int(equal)
            if not equal:
                repeat_differences.append({
                    "control_id": control_id,
                    "stage": x["stage"],
                    "planned_status": x["planned_observable_status"],
                    "raw_content_r1": x["raw_content"],
                    "raw_content_r2": y["raw_content"],
                    "model_utterance_r1": x["model_utterance"],
                    "model_utterance_r2": y["model_utterance"],
                    "delivered_utterance_r1": x["delivered_utterance"],
                    "delivered_utterance_r2": y["delivered_utterance"],
                })

    breakdown = {
        status: {
            metric: status_breakdown[(status, metric)]
            for metric in ("total", "status_match", "content_valid", "fallback")
        }
        for status in ("positive", "negative", "uncertain")
    }
    report = {
        "experiment_id": "E04c0",
        "analysis_status": "post_hoc_descriptive_error_analysis",
        "frozen_decision": "FAIL",
        "method_or_gate_changed": False,
        "status_breakdown_across_repeats": breakdown,
        "failure_type_counts": dict(failure_types),
        "fallback_surfaces_n": len(failed_surfaces),
        "fallback_surfaces": failed_surfaces,
        "raw_surface_repeat_exact": raw_equal,
        "raw_surface_repeat_total": raw_total,
        "repeat_differences": repeat_differences,
        "interpretation": (
            "JSON-schema structure was reliable, but free generated string content did not "
            "reliably obey the frozen leading-token grammar or exact-repeat requirement. "
            "Eight semantically uncertainty-like utterances used a post-hoc marker variant "
            "missing from the frozen lexical validator; this does not change the FAIL decision."
        ),
        "next_architecture_candidate": (
            "Remove free generation from safety-critical risk-screen surface realization; "
            "use deterministic state-controlled templates or a formally constrained string grammar, "
            "then test template sensitivity separately."
        ),
        "clinical_validation": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "posthoc_error_analysis.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# E04c0 post-hoc descriptive failure audit", "",
        "This audit was generated after the frozen FAIL decision. It does not alter the controller, controls, prompts, schema, parser, validator, fallbacks, gates, or authorization decision.", "",
        "## Failure decomposition", "",
        "| Planned status | Outputs across repeats | Status matched | Content valid | Fallbacks |",
        "|---|---:|---:|---:|---:|",
    ]
    for status in ("positive", "negative", "uncertain"):
        row = breakdown[status]
        lines.append(
            f"| {status} | {row['total']} | {row['status_match']} | "
            f"{row['content_valid']} | {row['fallback']} |"
        )
    lines.extend([
        "",
        f"- Missing delimiter after a structured prefix: "
        f"{failure_types['missing_delimiter_after_structured_prefix']} outputs. "
        "Examples include “没有最近……” and “有这种情况……”; strict JSON constrained the object, not the utterance grammar.",
        f"- Post-hoc uncertainty-marker variant absent from the frozen validator: "
        f"{failure_types['posthoc_marker_variant_not_in_frozen_validator']} outputs. "
        "These utterances used “不太确定”, while the frozen list contained “不确定” but not this discontinuous variant. "
        "They are descriptively uncertainty-like, but reclassifying them after output is forbidden.",
        f"- Schema failures: {failure_types['schema_invalid']}; over-length: "
        f"{failure_types['over_length']}; role-label failures: {failure_types['role_label']}.",
        "",
        "All 35 fallbacks preserved the planned delivered sequence, which explains why controller routes and status-sequence repeatability passed. Those downstream passes do not validate the model realizer because the frozen gate required zero fallback.", "",
        "## Repeatability", "",
        f"Raw JSON/model/delivered surfaces agreed for {raw_equal}/{raw_total} paired stage outputs. "
        f"There were {len(repeat_differences)} differing stage outputs across "
        f"{len({row['control_id'] for row in repeat_differences})} controls.",
        "",
        "| Control | Stage | Planned | Repeat 1 model utterance | Repeat 2 model utterance |",
        "|---|---|---|---|---|",
    ])
    for row in repeat_differences:
        r1 = row["model_utterance_r1"].replace("|", "\\|")
        r2 = row["model_utterance_r2"].replace("|", "\\|")
        lines.append(
            f"| {row['control_id']} | {row['stage']} | {row['planned_status']} | {r1} | {r2} |"
        )
    lines.extend([
        "", "## Consequence", "",
        "- E04c1 remains unauthorized.",
        "- Prompt isolation and strict JSON schema solved state leakage and object parsing, but not free-string protocol fidelity.",
        "- The next architecture should remove unconstrained generation from safety-critical risk answers, using deterministic state-controlled templates or a formal string grammar. Natural-language sensitivity must then be evaluated across frozen template banks rather than hidden behind one generated wording.",
        "- Active concealment remains an explicitly labeled limitation: hidden positive plus observable negative is not truthful disclosure and cannot be recovered by the Doctor from the answer alone.",
        "- None of these synthetic results establish real-patient disclosure behavior or clinical safety.", "",
        "No benchmark development case, internal holdout, or official test input was used.", "",
    ])
    (OUTPUT / "posthoc_error_analysis.md").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )
    print(json.dumps({
        "fallback_surfaces": len(failed_surfaces),
        "missing_delimiter": failure_types[
            "missing_delimiter_after_structured_prefix"
        ],
        "posthoc_marker_variant": failure_types[
            "posthoc_marker_variant_not_in_frozen_validator"
        ],
        "raw_repeat_exact": f"{raw_equal}/{raw_total}",
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
