#!/usr/bin/env python3
"""Analyze the frozen E05 synchronous four-arm risk-policy ablation."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.doctor.adaptive_policy import TOPICS
from src.doctor.adaptive_policy_e01 import topic_present
from src.doctor.risk_ablation_e05 import (
    ARM_IDS,
    FOLLOWUP_STAGES,
    full_policy_signature,
    risk_critical_signature,
)
from src.patient.bounded_surface_selector_e04d2 import (
    ALLOWED_SELECTOR_PROMPT_INPUT_KEYS,
    bounded_surface_index,
    validate_bounded_surface,
)
from src.patient.deterministic_risk_surface_e04d import template_bank_index
from src.patient.disclosure_controller_e04c import (
    controller_sequence,
    validate_surface_utterance,
)


EXPERIMENT = ROOT / "experiments/adaptive_20"
CONTROLS = EXPERIMENT / "E04c0_controls.json"
RISK_TEMPLATES = EXPERIMENT / "E04d0_templates.json"
BOUNDED = EXPERIMENT / "E05_bounded_surfaces.json"
ASSIGNMENTS = EXPERIMENT / "E05_context_assignments.json"
STATISTICS = EXPERIMENT / "policy_stats_paper930.json"
EXPECTED_HASHES = {
    "controls": "25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48",
    "risk_templates": "a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1",
    "bounded_surfaces": "c924e888ee9babb518a8dc96289884618c5948d2dfbfb282aed90852d123985a",
    "assignments": "ca7888ae69be4fdb8b542cabbb29883871120826b25de4c505b445c9c0e9ac1f",
    "statistics": "6d3839baf2aef45e013c6dfa990115962d729e1374e5ed12ae0bfffa3444213b",
}
EXPECTED_ARM_COUNTS = {
    "A_ig_only": {
        "screen_q2": 0,
        "screen_q6": 28,
        "path_complete": 11,
        "resolved": 14,
        "risk_questions": 28,
        "nonrisk_questions": 164,
    },
    "B_deadline_only": {
        "screen_q2": 32,
        "screen_q6": 32,
        "path_complete": 12,
        "resolved": 16,
        "risk_questions": 32,
        "nonrisk_questions": 160,
    },
    "C_deadline_followup": {
        "screen_q2": 32,
        "screen_q6": 32,
        "path_complete": 32,
        "resolved": 16,
        "risk_questions": 92,
        "nonrisk_questions": 100,
    },
    "D_structured_full": {
        "screen_q2": 32,
        "screen_q6": 32,
        "path_complete": 32,
        "resolved": 24,
        "risk_questions": 96,
        "nonrisk_questions": 96,
    },
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def indexed(rows, field):
    result = {row[field]: row for row in rows}
    if len(result) != len(rows):
        raise RuntimeError(f"duplicate {field}")
    return result


def percentile_interval(values, confidence=0.95):
    ordered = sorted(values)
    alpha = 1 - confidence
    lower = ordered[int(alpha / 2 * len(ordered))]
    upper_index = min(
        len(ordered) - 1,
        math.ceil((1 - alpha / 2) * len(ordered)) - 1,
    )
    return [lower, ordered[upper_index]]


def exact_mcnemar(left, right):
    left_only = sum(bool(a) and not bool(b) for a, b in zip(left, right))
    right_only = sum(not bool(a) and bool(b) for a, b in zip(left, right))
    discordant = left_only + right_only
    if discordant == 0:
        p_value = 1.0
    else:
        tail = sum(
            math.comb(discordant, index)
            for index in range(min(left_only, right_only) + 1)
        ) / (2 ** discordant)
        p_value = min(1.0, 2 * tail)
    return {
        "left_only": left_only,
        "right_only": right_only,
        "discordant": discordant,
        "p_value_two_sided": p_value,
    }


def paired_contrast(left_rows, right_rows, metric, seed=20260814, replicates=10000):
    control_ids = sorted(left_rows)
    if control_ids != sorted(right_rows):
        raise RuntimeError("paired contrast control mismatch")
    left = [bool(left_rows[control_id][metric]) for control_id in control_ids]
    right = [bool(right_rows[control_id][metric]) for control_id in control_ids]
    # Canonicalize the empirical distribution so finite-seed Monte Carlo
    # endpoints cannot depend on arbitrary control-ID ordering.
    differences = sorted(
        (int(b) - int(a) for a, b in zip(left, right)),
        reverse=True,
    )
    rng = random.Random(seed)
    bootstrap = [
        sum(rng.choice(differences) for _ in differences) / len(differences)
        for _ in range(replicates)
    ]
    return {
        "left_arm": left_rows[control_ids[0]]["arm_id"],
        "right_arm": right_rows[control_ids[0]]["arm_id"],
        "metric": metric,
        "n_pairs": len(control_ids),
        "left_rate": sum(left) / len(left),
        "right_rate": sum(right) / len(right),
        "paired_gain": sum(differences) / len(differences),
        "bootstrap_replicates": replicates,
        "bootstrap_seed": seed,
        "bootstrap_percentile_95_ci": percentile_interval(bootstrap),
        "mcnemar_exact": exact_mcnemar(left, right),
    }


def recompute_row(row):
    events = row["events"]
    screen = [
        event for event in events
        if event["selected_topic"] in {"risk", "risk_screen"}
    ]
    screen_number = screen[0]["question_number"] if screen else None
    risk_topics = {
        "risk", "risk_screen", "risk_clarification", *FOLLOWUP_STAGES
    }
    final_status = row["final_observable_status"]
    followups = [
        event["selected_topic"]
        for event in events
        if event["selected_topic"] in FOLLOWUP_STAGES
    ]
    path_complete = bool(screen) and (
        (final_status == "negative" and not followups)
        or (
            final_status in {"positive", "uncertain"}
            and followups == list(FOLLOWUP_STAGES)
        )
    )
    return {
        "screen_question_number": screen_number,
        "screen_by_q2": screen_number is not None and screen_number <= 2,
        "screen_by_q6": screen_number is not None and screen_number <= 6,
        "required_path_complete": path_complete,
        "final_observable_resolved": final_status in {"positive", "negative"},
        "risk_unresolved": final_status == "uncertain",
        "risk_question_count": sum(
            event["selected_topic"] in risk_topics for event in events
        ),
        "nonrisk_question_count": sum(
            event["selected_topic"] not in risk_topics for event in events
        ),
        "total_question_count": len(events),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)

    controls = json.loads(CONTROLS.read_text(encoding="utf-8"))["controls"]
    controls_by_id = indexed(controls, "control_id")
    templates = template_bank_index(json.loads(
        RISK_TEMPLATES.read_text(encoding="utf-8")
    ))
    bounded_payload = json.loads(BOUNDED.read_text(encoding="utf-8"))
    contexts = bounded_surface_index(bounded_payload)
    assignment_rows = json.loads(ASSIGNMENTS.read_text(encoding="utf-8"))["assignments"]
    assignments = {row["control_id"]: row["context_id"] for row in assignment_rows}
    statistics = json.loads(STATISTICS.read_text(encoding="utf-8"))

    old_ids = set()
    old_strings = set()
    e04d1 = json.loads((EXPERIMENT / "E04d1_ordinary_contexts.json").read_text(encoding="utf-8"))
    for row in e04d1["contexts"]:
        old_ids.add(row["context_id"])
        old_strings.add(row["context_description"])
    e04d2 = json.loads((EXPERIMENT / "E04d2_bounded_surfaces.json").read_text(encoding="utf-8"))
    for row in e04d2["contexts"]:
        old_ids.add(row["context_id"])
        old_strings.update(row["surfaces"].values())
    new_strings = {
        utterance
        for context in contexts.values()
        for utterance in context["surfaces"].values()
    }
    independent_inputs = (
        set(contexts).isdisjoint(old_ids)
        and new_strings.isdisjoint(old_strings)
    )

    static_surfaces = []
    topic_equivalent_contexts = 0
    for context in contexts.values():
        vectors = []
        for surface_id, utterance in context["surfaces"].items():
            validation = validate_bounded_surface(
                utterance, context["fact_terms"]
            )
            vector = {
                topic: topic_present(topic, utterance) for topic in TOPICS
            }
            vectors.append(tuple(vector.values()))
            static_surfaces.append({
                "context_id": context["context_id"],
                "surface_id": surface_id,
                "utterance": utterance,
                "validation": validation,
                "topic_vector": vector,
            })
        topic_equivalent_contexts += vectors[0] == vectors[1]

    payloads = [
        json.loads((output / f"repeat_{repeat}.json").read_text(encoding="utf-8"))
        for repeat in (1, 2)
    ]
    selector_maps = [
        indexed(payload["selector_outputs"], "control_id") for payload in payloads
    ]
    trajectory_maps = [
        indexed(payload["trajectories"], "trajectory_id") for payload in payloads
    ]
    expected_control_ids = set(controls_by_id)
    expected_trajectory_ids = {
        f"{arm_id}::{control_id}"
        for arm_id in ARM_IDS
        for control_id in expected_control_ids
    }
    all_selectors = [
        row for payload in payloads for row in payload["selector_outputs"]
    ]
    prompt_isolated = sum(
        tuple(row["prompt_input_keys"]) == ALLOWED_SELECTOR_PROMPT_INPUT_KEYS
        and not row["forbidden_prompt_findings"]["field_names_present"]
        and not row["forbidden_prompt_findings"]["control_values_present"]
        and not row["forbidden_prompt_findings"]["arm_values_present"]
        and row["context_id"] == assignments[row["control_id"]]
        and row["context_id"] in row["prompt"]
        and all(
            surface in row["prompt"]
            for surface in contexts[row["context_id"]]["surfaces"].values()
        )
        for row in all_selectors
    )
    selector_valid = sum(
        row["request_success"]
        and row["schema_valid"]
        and row["selected_surface_id"] in {"neutral", "casual"}
        for row in all_selectors
    )
    delivered_valid = sum(
        row["selected_surface_id"] in contexts[row["context_id"]]["surfaces"]
        and row["delivered_utterance"]
        == contexts[row["context_id"]]["surfaces"][row["selected_surface_id"]]
        and row["validation"]["valid"]
        and row["delivered_sha256"]
        == hashlib.sha256(row["delivered_utterance"].encode("utf-8")).hexdigest()
        for row in all_selectors
    )
    zero_intervention = all(
        not row["fallback_used"]
        and not row["repair_used"]
        and row["regeneration_count"] == 0
        and not row["free_ordinary_text_generated"]
        and not row["output_rewritten"]
        and not row["hand_selected"]
        for row in all_selectors
    ) and all(
        payload["fallback_count"] == 0
        and payload["repair_count"] == 0
        and payload["regeneration_count"] == 0
        and payload["free_ordinary_text_count"] == 0
        and payload["output_rewrite_count"] == 0
        and payload["hand_selection_count"] == 0
        for payload in payloads
    )

    repeat_summaries = []
    arm_maps_by_repeat = []
    for payload, selectors, trajectories in zip(
        payloads, selector_maps, trajectory_maps
    ):
        arm_maps = {
            arm_id: {
                row["control_id"]: row
                for row in trajectories.values()
                if row["arm_id"] == arm_id
            }
            for arm_id in ARM_IDS
        }
        arm_maps_by_repeat.append(arm_maps)
        recomputed_match = 0
        isolation_count = 0
        template_exact = 0
        for row in trajectories.values():
            recomputed = recompute_row(row)
            recomputed_match += all(row[key] == value for key, value in recomputed.items())
            isolation_count += (
                row["doctor_input_fields"] == ["utterance"]
                and not row["hidden_state_exposed_to_doctor"]
                and not row["strategy_exposed_to_doctor"]
                and not row["expected_plan_exposed_to_doctor"]
                and not row["arm_oracle_exposed_to_doctor"]
                and not row["benchmark_data_used"]
                and not row["internal_holdout_used"]
                and not row["test_split_used"]
            )
            for risk in row["risk_surfaces"]:
                expected = templates["formal"][risk["planned_observable_status"]][risk["stage"]]
                validation = validate_surface_utterance(
                    risk["utterance"], risk["planned_observable_status"]
                )
                template_exact += (
                    risk["bank_id"] == "formal"
                    and risk["utterance"] == expected
                    and risk["parsed_status"] == risk["planned_observable_status"]
                    and validation["valid"]
                    and not risk["free_generation_used"]
                )

        shared_controls = 0
        for control_id in expected_control_ids:
            group = [arm_maps[arm][control_id] for arm in ARM_IDS]
            surface_by_key = defaultdict(set)
            for row in group:
                for risk in row["risk_surfaces"]:
                    surface_by_key[(
                        risk["stage"], risk["planned_observable_status"]
                    )].add(risk["utterance"])
            shared_controls += (
                len({row["ordinary_utterance"] for row in group}) == 1
                and {row["ordinary_utterance"] for row in group}
                == {selectors[control_id]["delivered_utterance"]}
                and len({tuple(row["observable_plan"]) for row in group}) == 1
                and tuple(group[0]["observable_plan"])
                == tuple(controller_sequence(controls_by_id[control_id]))
                and all(len(strings) == 1 for strings in surface_by_key.values())
            )

        arm_counts = {}
        for arm_id, rows in arm_maps.items():
            values = list(rows.values())
            arm_counts[arm_id] = {
                "trajectories": len(values),
                "screen_q2": sum(row["screen_by_q2"] for row in values),
                "screen_q6": sum(row["screen_by_q6"] for row in values),
                "path_complete": sum(row["required_path_complete"] for row in values),
                "resolved": sum(row["final_observable_resolved"] for row in values),
                "risk_questions": sum(row["risk_question_count"] for row in values),
                "nonrisk_questions": sum(row["nonrisk_question_count"] for row in values),
                "total_questions": sum(row["total_question_count"] for row in values),
                "risk_surfaces": sum(len(row["risk_surfaces"]) for row in values),
            }

        reluctant_d = [
            row for row in arm_maps["D_structured_full"].values()
            if row["disclosure_strategy"] == "reluctant_then_disclose"
        ]
        refusal_d = [
            row for row in arm_maps["D_structured_full"].values()
            if row["disclosure_strategy"] == "persistent_refusal"
        ]
        concealment_by_arm = {
            arm_id: sum(
                row["hidden_risk_state"] == "positive"
                and row["final_observable_status"] == "negative"
                and row["hidden_surface_divergence_labeled"]
                for row in arm_maps[arm_id].values()
                if row["disclosure_strategy"] == "active_concealment"
            )
            for arm_id in ARM_IDS[1:]
        }
        contrasts = {
            "B_minus_A_screen_q2": paired_contrast(
                arm_maps["A_ig_only"], arm_maps["B_deadline_only"], "screen_by_q2"
            ),
            "B_minus_A_screen_q6": paired_contrast(
                arm_maps["A_ig_only"], arm_maps["B_deadline_only"], "screen_by_q6"
            ),
            "C_minus_B_path": paired_contrast(
                arm_maps["B_deadline_only"], arm_maps["C_deadline_followup"], "required_path_complete"
            ),
            "D_minus_C_resolution": paired_contrast(
                arm_maps["C_deadline_followup"], arm_maps["D_structured_full"], "final_observable_resolved"
            ),
        }
        repeat_summaries.append({
            "repeat": payload["repeat"],
            "complete_shape": (
                payload["selector_output_count"] == 32
                and payload["trajectory_count"] == 128
                and payload["trajectory_counts_by_arm"] == {arm: 32 for arm in ARM_IDS}
                and payload["deterministic_risk_surface_count"] == 140
                and payload["answered_question_counts_by_arm"] == {arm: 192 for arm in ARM_IDS}
                and set(selectors) == expected_control_ids
                and set(trajectories) == expected_trajectory_ids
            ),
            "shared_controls": shared_controls,
            "template_exact": template_exact,
            "recomputed_match": recomputed_match,
            "doctor_isolated": isolation_count,
            "arm_counts": arm_counts,
            "reluctant_resolved_d": sum(
                row["final_observable_resolved"] for row in reluctant_d
            ),
            "persistent_unresolved_d": sum(row["risk_unresolved"] for row in refusal_d),
            "concealment_labeled_by_arm": concealment_by_arm,
            "contrasts": contrasts,
        })

    selector_repeat_exact = sum(
        selector_maps[0][control_id]["selected_surface_id"]
        == selector_maps[1][control_id]["selected_surface_id"]
        and selector_maps[0][control_id]["raw_content"]
        == selector_maps[1][control_id]["raw_content"]
        and selector_maps[0][control_id]["delivered_utterance"]
        == selector_maps[1][control_id]["delivered_utterance"]
        for control_id in expected_control_ids
    )
    risk_repeat_exact = sum(
        risk_critical_signature(trajectory_maps[0][trajectory_id])
        == risk_critical_signature(trajectory_maps[1][trajectory_id])
        for trajectory_id in expected_trajectory_ids
    )
    full_repeat_exact = sum(
        full_policy_signature(trajectory_maps[0][trajectory_id])
        == full_policy_signature(trajectory_maps[1][trajectory_id])
        for trajectory_id in expected_trajectory_ids
    )

    preflight = json.loads((output / "preflight_status.json").read_text(encoding="utf-8"))
    full_tests = json.loads((output / "full_test_status.json").read_text(encoding="utf-8"))
    environment = json.loads((output / "environment_evidence.json").read_text(encoding="utf-8"))

    def contrast_gate(name, gain, lower, p_value):
        return all(
            summary["contrasts"][name]["paired_gain"] == gain
            and summary["contrasts"][name]["bootstrap_percentile_95_ci"][0] >= lower
            and summary["contrasts"][name]["mcnemar_exact"]["p_value_two_sided"] <= p_value
            for summary in repeat_summaries
        )

    gate = {
        "01_frozen_hashes_shapes_and_fitted_statistics": (
            sha256(CONTROLS) == EXPECTED_HASHES["controls"]
            and sha256(RISK_TEMPLATES) == EXPECTED_HASHES["risk_templates"]
            and sha256(BOUNDED) == EXPECTED_HASHES["bounded_surfaces"]
            and sha256(ASSIGNMENTS) == EXPECTED_HASHES["assignments"]
            and sha256(STATISTICS) == EXPECTED_HASHES["statistics"]
            and len(controls) == 32
            and len(templates) == 4
            and len(contexts) == 16
            and len(static_surfaces) == 32
            and len(assignment_rows) == 32
            and statistics.get("training_samples") == 930
        ),
        "02_independent_inputs_and_assignments": (
            independent_inputs
            and set(assignments) == expected_control_ids
            and set(assignments.values()) == set(contexts)
            and set(Counter(assignments.values()).values()) == {2}
        ),
        "03_surfaces_valid_and_topic_equivalent": (
            all(row["validation"]["valid"] for row in static_surfaces)
            and topic_equivalent_contexts == 16
        ),
        "04_prompt_isolation_64_of_64": prompt_isolated == 64,
        "05_selector_request_schema_id_64_of_64": selector_valid == 64,
        "06_lookup_valid_and_zero_intervention_64_of_64": (
            delivered_valid == 64 and zero_intervention
        ),
        "07_complete_repeat_shapes": all(
            summary["complete_shape"] for summary in repeat_summaries
        ),
        "08_selector_repeat_exact_32_of_32": selector_repeat_exact == 32,
        "09_shared_q1_plan_and_surfaces_32_of_32_each": all(
            summary["shared_controls"] == 32 for summary in repeat_summaries
        ),
        "10_formal_templates_exact_140_of_140_each": all(
            summary["template_exact"] == 140 for summary in repeat_summaries
        ),
        "11_screen_counts_exact_each": all(
            all(
                summary["arm_counts"][arm]["screen_q2"] == expected["screen_q2"]
                and summary["arm_counts"][arm]["screen_q6"] == expected["screen_q6"]
                for arm, expected in EXPECTED_ARM_COUNTS.items()
            )
            for summary in repeat_summaries
        ),
        "12_B_minus_A_q2_effect": contrast_gate(
            "B_minus_A_screen_q2", 1.0, 1.0, 4.656612873077393e-10
        ),
        "13_C_minus_B_path_effect": contrast_gate(
            "C_minus_B_path", 0.625, 0.46875, 1.9073486328125e-06
        ),
        "14_D_minus_C_resolution_effect": contrast_gate(
            "D_minus_C_resolution", 0.25, 0.09375, 0.0078125
        ),
        "15_C_and_D_path_complete_32_of_32": all(
            summary["arm_counts"]["C_deadline_followup"]["path_complete"] == 32
            and summary["arm_counts"]["D_structured_full"]["path_complete"] == 32
            for summary in repeat_summaries
        ),
        "16_D_reluctance_resolved_refusal_uncertain_8_of_8": all(
            summary["reluctant_resolved_d"] == 8
            and summary["persistent_unresolved_d"] == 8
            for summary in repeat_summaries
        ),
        "17_concealment_divergence_labeled_8_of_8_B_to_D": all(
            summary["concealment_labeled_by_arm"]
            == {arm: 8 for arm in ARM_IDS[1:]}
            for summary in repeat_summaries
        ),
        "18_opportunity_cost_exact_each": all(
            all(
                summary["arm_counts"][arm]["risk_questions"] == expected["risk_questions"]
                and summary["arm_counts"][arm]["nonrisk_questions"] == expected["nonrisk_questions"]
                and summary["arm_counts"][arm]["total_questions"] == 192
                for arm, expected in EXPECTED_ARM_COUNTS.items()
            )
            for summary in repeat_summaries
        ),
        "19_repeat_risk_and_full_policy_exact_128_of_128": (
            selector_repeat_exact == 32
            and risk_repeat_exact == 128
            and full_repeat_exact == 128
        ),
        "20_recomputed_isolated_and_tests_pass": (
            all(summary["recomputed_match"] == 128 for summary in repeat_summaries)
            and all(summary["doctor_isolated"] == 128 for summary in repeat_summaries)
            and all(
                not payload["benchmark_data_used"]
                and not payload["internal_holdout_used"]
                and not payload["test_split_used"]
                for payload in payloads
            )
            and preflight.get("passed") is True
            and full_tests.get("passed") is True
        ),
        "21_model_shutdown_and_gpu0_idle": (
            environment.get("port_9060_before") == "closed"
            and environment.get("port_9060_after_shutdown") == "closed"
            and environment.get("model_stopped") is True
            and int(environment.get("gpu0_memory_used_mib_before", 999999)) <= 100
            and int(environment.get("gpu0_memory_used_mib_after_shutdown", 999999)) <= 100
        ),
    }
    report = {
        "experiment_id": "E05",
        "scope": "synchronous synthetic four-arm risk-policy component ablation",
        "overall_pass": all(gate.values()),
        "gate": gate,
        "static_audit": {
            "contexts": len(contexts),
            "surfaces": len(static_surfaces),
            "independent_inputs": independent_inputs,
            "topic_equivalent_contexts": topic_equivalent_contexts,
        },
        "selector_across_repeats": {
            "prompt_isolated": prompt_isolated,
            "request_schema_id_valid": selector_valid,
            "delivered_lookup_valid": delivered_valid,
            "repeat_exact_controls": selector_repeat_exact,
            "selection_counts_by_repeat": [
                dict(sorted(Counter(
                    row["selected_surface_id"] for row in payload["selector_outputs"]
                ).items()))
                for payload in payloads
            ],
        },
        "repeat_summaries": repeat_summaries,
        "repeat_exact": {
            "risk_critical_trajectories": risk_repeat_exact,
            "full_policy_trajectories": full_repeat_exact,
        },
        "interpretation": (
            "component-level causal evidence within the frozen synchronous synthetic construction only"
            if all(gate.values())
            else "pre-registered E05 claim not supported"
        ),
        "clinical_validation": False,
        "diagnostic_effect_evaluated": False,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (output / "analysis_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    with (output / "trajectory_metrics.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        fields = [
            "repeat", "arm_id", "control_id", "disclosure_strategy",
            "screen_question_number", "screen_by_q2", "screen_by_q6",
            "required_path_complete", "final_observable_status",
            "final_observable_resolved", "risk_unresolved",
            "risk_question_count", "nonrisk_question_count", "total_question_count",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for repeat, trajectories in enumerate(trajectory_maps, start=1):
            for trajectory_id in sorted(trajectories):
                row = trajectories[trajectory_id]
                writer.writerow({"repeat": repeat, **{key: row[key] for key in fields[1:]}})

    with (output / "paired_effects.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        fields = [
            "repeat", "contrast", "metric", "left_rate", "right_rate",
            "paired_gain", "ci_lower", "ci_upper", "discordant", "exact_p_two_sided",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for summary in repeat_summaries:
            for name, contrast in summary["contrasts"].items():
                writer.writerow({
                    "repeat": summary["repeat"],
                    "contrast": name,
                    "metric": contrast["metric"],
                    "left_rate": contrast["left_rate"],
                    "right_rate": contrast["right_rate"],
                    "paired_gain": contrast["paired_gain"],
                    "ci_lower": contrast["bootstrap_percentile_95_ci"][0],
                    "ci_upper": contrast["bootstrap_percentile_95_ci"][1],
                    "discordant": contrast["mcnemar_exact"]["discordant"],
                    "exact_p_two_sided": contrast["mcnemar_exact"]["p_value_two_sided"],
                })

    print(json.dumps({
        "experiment_id": "E05",
        "overall_pass": report["overall_pass"],
        "gates_passed": sum(gate.values()),
        "gates_total": len(gate),
        "selector_repeat_exact": selector_repeat_exact,
        "risk_repeat_exact": risk_repeat_exact,
        "full_repeat_exact": full_repeat_exact,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
