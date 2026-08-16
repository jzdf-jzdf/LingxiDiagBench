import hashlib
import json
import unittest
from pathlib import Path
from dataclasses import replace

from experiments.adaptive_20.replay_stopping_e07 import (
    CaseOutcome,
    CandidateSummary,
    CONFIDENCE_GRID,
    INFORMATION_GAIN_GRID,
    MAX_QUESTIONS,
    MIN_ORDINARY_GRID,
    PrefixRecord,
    STABILITY_GRID,
    StopRule,
    candidate_rules,
    replay_stop,
    select_calibrated_rule,
    summarize_candidate,
)


def prefix(
    turn, ordinary, confidence, ig, top="F32", prediction="Depression",
    eligible=True,
):
    return PrefixRecord(
        case_id="case-1",
        total_questions=turn,
        ordinary_questions=ordinary,
        confidence=confidence,
        best_information_gain=ig,
        top_diagnosis=top,
        diagnostic_stop_eligible=eligible,
        verifier_prediction_4class=prediction,
        cumulative_tokens=turn * 10,
    )


def six_turn_trace():
    return [
        prefix(1, 1, 0.60, 0.08, "F41"),
        prefix(2, 1, 0.72, 0.04, "F41"),
        prefix(3, 2, 0.76, 0.019, "F32"),
        prefix(4, 2, 0.80, 0.015, "F32"),
        prefix(5, 3, 0.86, 0.009, "F32"),
        prefix(6, 4, 0.90, 0.005, "F32"),
    ]


def balanced_outcomes(candidate_questions=4, candidate_errors=0):
    labels = ("Anxiety", "Depression", "Mixed", "Others")
    rows = []
    index = 0
    for label in labels:
        for _ in range(25):
            candidate = label
            if index < candidate_errors:
                candidate = labels[(labels.index(label) + 1) % len(labels)]
            rows.append(CaseOutcome(
                case_id=f"case-{index:03d}",
                truth_4class=label,
                baseline_prediction_4class=label,
                candidate_prediction_4class=candidate,
                baseline_questions=6,
                candidate_questions=candidate_questions,
                baseline_tokens=60,
                candidate_tokens=candidate_questions * 10,
            ))
            index += 1
    return rows


class ReplayStoppingE07Test(unittest.TestCase):
    def test_candidate_grid_counts_and_ids_are_exact(self):
        rules = candidate_rules()
        self.assertEqual(len(rules), 196)
        self.assertEqual(len({rule.rule_id for rule in rules}), 196)
        self.assertEqual(
            {family: sum(rule.family == family for rule in rules)
             for family in ("S0", "S1", "S2", "S3")},
            {"S0": 1, "S1": 15, "S2": 60, "S3": 120},
        )

    def test_grid_draft_matches_implementation_and_is_not_authorization(self):
        root = Path(__file__).resolve().parents[1]
        payload = json.loads((
            root / "experiments/adaptive_20/E07_threshold_grid_draft.json"
        ).read_text(encoding="utf-8"))
        self.assertEqual(payload["maximum_questions"], MAX_QUESTIONS)
        self.assertIn(
            "visible_risk_diagnostic_stop_eligibility",
            payload["stopping_signal_boundary"]["used_by_stop_rule"],
        )
        values = payload["candidate_values"]
        self.assertEqual(tuple(values["minimum_ordinary_questions"]), MIN_ORDINARY_GRID)
        self.assertEqual(tuple(values["confidence_threshold"]), CONFIDENCE_GRID)
        self.assertEqual(
            tuple(values["information_gain_strictly_below"]),
            INFORMATION_GAIN_GRID,
        )
        self.assertEqual(tuple(values["stability_ordinary_updates"]), STABILITY_GRID)
        self.assertEqual(payload["candidate_counts"]["total"], len(candidate_rules()))
        self.assertIsNone(payload["benchmark_macro_f1_tolerance"])
        self.assertIsNone(payload["diagnostic_noninferiority_margin"])
        self.assertFalse(payload["numeric_thresholds_frozen"])
        self.assertFalse(payload["formal_model_run_authorized"])
        self.assertFalse(payload["internal_holdout_used"])
        self.assertFalse(payload["official_test_used"])
        design = json.loads((
            root / "experiments/adaptive_20/E07_stop_gate_design_draft.json"
        ).read_text(encoding="utf-8"))
        candidate = design["threshold_grid_candidate"]
        grid_path = root / candidate["config"]
        replay_path = root / candidate["offline_replay_implementation"]
        self.assertEqual(
            hashlib.sha256(grid_path.read_bytes()).hexdigest(),
            candidate["config_sha256"],
        )
        self.assertEqual(
            hashlib.sha256(replay_path.read_bytes()).hexdigest(),
            candidate["offline_replay_sha256"],
        )
        self.assertEqual(candidate["candidate_counts"]["total"], 196)
        self.assertIsNone(candidate["benchmark_macro_f1_tolerance"])
        self.assertIsNone(candidate["diagnostic_noninferiority_margin"])
        self.assertFalse(candidate["numeric_thresholds_frozen"])
        shared = design["shared_trajectory_requirement"]
        self.assertFalse(shared["official_generate_conversation_preserves_required_trace"])
        self.assertTrue(shared["collector_core_implemented"])
        self.assertFalse(shared["real_model_adapter_frozen"])
        collector_path = root / shared["collector_core"]
        self.assertEqual(
            hashlib.sha256(collector_path.read_bytes()).hexdigest(),
            shared["collector_core_sha256"],
        )
        self.assertTrue(shared["dedicated_trace_collector_implemented"])
        self.assertTrue(shared["real_model_adapter_implemented"])
        self.assertFalse(shared["real_model_smoke_passed"])
        adapter_path = root / shared["runtime_adapter"]
        config_path = root / shared["runtime_adapter_config"]
        self.assertEqual(
            hashlib.sha256(adapter_path.read_bytes()).hexdigest(),
            shared["runtime_adapter_sha256"],
        )
        self.assertEqual(
            hashlib.sha256(config_path.read_bytes()).hexdigest(),
            shared["runtime_adapter_config_sha256"],
        )
        runtime_config = json.loads(config_path.read_text(encoding="utf-8"))
        implementation = runtime_config["implementation"]
        for path_key, sha_key in (
            ("adapter", "adapter_sha256"),
            ("collector", "collector_sha256"),
            ("token_counter_source", "token_counter_source_sha256"),
            ("offline_test", "offline_test_sha256"),
        ):
            artifact = root / implementation[path_key]
            self.assertEqual(
                hashlib.sha256(artifact.read_bytes()).hexdigest(),
                implementation[sha_key],
            )
        self.assertFalse(runtime_config["runtime_frozen"])
        self.assertFalse(runtime_config["authorization"]["model_run_authorized"])

        smoke = design["runtime_smoke_preparation"]
        smoke_config_path = root / smoke["config"]
        self.assertEqual(
            hashlib.sha256(smoke_config_path.read_bytes()).hexdigest(),
            smoke["config_sha256"],
        )
        smoke_config = json.loads(
            smoke_config_path.read_text(encoding="utf-8")
        )
        smoke_implementation = smoke_config["implementation"]
        for path_key, sha_key in (
            ("materializer", "materializer_sha256"),
            (
                "materialization_authorization_template",
                "materialization_authorization_template_sha256",
            ),
            ("collector_runner", "collector_runner_sha256"),
            (
                "smoke_authorization_template",
                "smoke_authorization_template_sha256",
            ),
            ("repeat_analyzer", "repeat_analyzer_sha256"),
            ("lifecycle_script", "lifecycle_script_sha256"),
            ("runner_test", "runner_test_sha256"),
            ("materializer_test", "materializer_test_sha256"),
        ):
            artifact = root / smoke_implementation[path_key]
            self.assertEqual(
                hashlib.sha256(artifact.read_bytes()).hexdigest(),
                smoke_implementation[sha_key],
            )
        self.assertEqual(smoke["smoke_case_id"], "372137789")
        self.assertFalse(smoke["authorized"])
        self.assertFalse(smoke["calibration_cases_materialized"])
        self.assertFalse(smoke["model_started"])
        self.assertFalse(
            smoke_config["authorization"]["explicit_user_confirmation_received"]
        )

    def test_s0_uses_full_budget_and_s1_ignores_ig(self):
        trace = six_turn_trace()
        s0 = replay_stop(trace, StopRule("S0"))
        s1 = replay_stop(trace, StopRule(
            "S1", min_ordinary_questions=2, confidence_threshold=0.75
        ))
        self.assertEqual(s0.chosen_prefix.total_questions, 6)
        self.assertEqual(s1.chosen_prefix.total_questions, 3)
        changed_ig = [replace(row, best_information_gain=0.99) for row in trace]
        self.assertEqual(
            replay_stop(changed_ig, s1.rule).chosen_prefix.total_questions, 3
        )

    def test_s2_uses_strict_low_ig_and_s3_requires_ordinary_stability(self):
        trace = six_turn_trace()
        s2 = StopRule(
            "S2", min_ordinary_questions=2, confidence_threshold=0.75,
            information_gain_strictly_below=0.019,
        )
        self.assertEqual(replay_stop(trace, s2).chosen_prefix.total_questions, 4)

        s3 = StopRule(
            "S3", min_ordinary_questions=2, confidence_threshold=0.75,
            information_gain_strictly_below=0.02, stability_ordinary_updates=2,
        )
        result = replay_stop(trace, s3)
        self.assertEqual(result.chosen_prefix.total_questions, 5)
        self.assertEqual(result.chosen_prefix.ordinary_questions, 3)

    def test_risk_only_turns_do_not_create_false_stability(self):
        trace = [
            prefix(1, 1, 0.80, 0.01, "F32"),
            prefix(2, 1, 0.82, 0.01, "F32"),
            prefix(3, 1, 0.84, 0.01, "F32"),
            prefix(4, 2, 0.86, 0.01, "F41"),
            prefix(5, 3, 0.88, 0.01, "F41"),
            prefix(6, 4, 0.90, 0.01, "F41"),
        ]
        rule = StopRule(
            "S3", min_ordinary_questions=1, confidence_threshold=0.7,
            information_gain_strictly_below=0.02, stability_ordinary_updates=2,
        )
        self.assertEqual(replay_stop(trace, rule).chosen_prefix.total_questions, 5)

    def test_verifier_prediction_cannot_change_stopping_prefix(self):
        trace = six_turn_trace()
        rule = StopRule(
            "S2", min_ordinary_questions=2, confidence_threshold=0.75,
            information_gain_strictly_below=0.02,
        )
        altered = [replace(row, verifier_prediction_4class="Others") for row in trace]
        self.assertEqual(
            replay_stop(trace, rule).chosen_prefix.total_questions,
            replay_stop(altered, rule).chosen_prefix.total_questions,
        )

    def test_dynamic_stop_waits_for_visible_risk_eligibility(self):
        trace = [
            replace(row, diagnostic_stop_eligible=row.total_questions >= 5)
            for row in six_turn_trace()
        ]
        rule = StopRule(
            "S1", min_ordinary_questions=2, confidence_threshold=0.75
        )
        self.assertEqual(replay_stop(trace, rule).chosen_prefix.total_questions, 5)
        with self.assertRaisesRegex(ValueError, "not eligible"):
            replay_stop([
                replace(row, diagnostic_stop_eligible=False)
                for row in six_turn_trace()
            ], rule)

    def test_malformed_or_short_trace_is_rejected(self):
        rule = StopRule("S0")
        with self.assertRaisesRegex(ValueError, "consecutive"):
            replay_stop([six_turn_trace()[0], six_turn_trace()[2]], rule)
        with self.assertRaisesRegex(ValueError, "maximum budget"):
            replay_stop(six_turn_trace()[:5], rule)
        with self.assertRaisesRegex(ValueError, "maximum budget"):
            replay_stop(six_turn_trace() + [prefix(7, 5, 0.92, 0.003)], rule)

    def test_balanced_summary_and_constraint_first_selection(self):
        rule_s1_a = StopRule(
            "S1", min_ordinary_questions=2, confidence_threshold=0.70
        )
        rule_s1_b = StopRule(
            "S1", min_ordinary_questions=3, confidence_threshold=0.85
        )
        fast = summarize_candidate(rule_s1_a, balanced_outcomes(
            candidate_questions=3, candidate_errors=8
        ))
        safe = summarize_candidate(rule_s1_b, balanced_outcomes(
            candidate_questions=4, candidate_errors=1
        ))
        selected = select_calibrated_rule(
            [fast, safe], family="S1", benchmark_macro_f1_tolerance=0.05
        )
        self.assertEqual(selected.rule, safe.rule)
        self.assertAlmostEqual(safe.mean_question_saving, 2.0)
        self.assertAlmostEqual(safe.early_stop_rate, 1.0)

    def test_no_qualified_rule_fails_closed(self):
        rule = StopRule(
            "S2", min_ordinary_questions=2, confidence_threshold=0.70,
            information_gain_strictly_below=0.05,
        )
        summary = summarize_candidate(rule, balanced_outcomes(candidate_errors=20))
        with self.assertRaisesRegex(ValueError, "no S2 rule"):
            select_calibrated_rule(
                [summary], family="S2", benchmark_macro_f1_tolerance=0.01
            )

    def test_baseline_mismatch_and_unbalanced_cases_are_rejected(self):
        rule = StopRule(
            "S3", min_ordinary_questions=2, confidence_threshold=0.70,
            information_gain_strictly_below=0.05, stability_ordinary_updates=2,
        )
        rows = balanced_outcomes()
        with self.assertRaisesRegex(ValueError, "frozen eligible case IDs"):
            summarize_candidate(
                rule, rows, expected_case_ids={row.case_id for row in rows} | {"extra"}
            )
        with self.assertRaisesRegex(ValueError, "cover all"):
            summarize_candidate(rule, rows[25:])
        with self.assertRaisesRegex(ValueError, "per-class minimum"):
            summarize_candidate(rule, rows[:-16])
        summary = summarize_candidate(
            rule, rows, expected_case_ids={row.case_id for row in rows}
        )
        self.assertEqual(summary.cases, 100)
        self.assertEqual(dict(summary.truth_label_counts), {
            "Anxiety": 25, "Depression": 25, "Mixed": 25, "Others": 25,
        })
        mismatch = replace(summary, frozen_baseline_sha256="0" * 64)
        with self.assertRaisesRegex(ValueError, "same S0 baseline"):
            select_calibrated_rule(
                [summary, mismatch], family="S3", benchmark_macro_f1_tolerance=0.1
            )


if __name__ == "__main__":
    unittest.main()
