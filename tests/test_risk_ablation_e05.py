import json
import unittest
from collections import Counter
from pathlib import Path

from src.doctor.adaptive_policy import TOPICS
from src.doctor.adaptive_policy_e01 import topic_present
from src.doctor.risk_ablation_e05 import (
    ARM_IDS,
    FOLLOWUP_STAGES,
    full_policy_signature,
    make_policy,
    risk_critical_signature,
    run_ablation_trajectory,
)
from src.patient.bounded_surface_selector_e04d2 import (
    bounded_surface_index,
    validate_bounded_surface,
)
from src.patient.deterministic_risk_surface_e04d import DeterministicRiskSurfaceAdapter


ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = ROOT / "experiments/adaptive_20"


class RiskAblationE05Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.controls = json.loads(
            (EXPERIMENT / "E04c0_controls.json").read_text(encoding="utf-8")
        )["controls"]
        cls.context_payload = json.loads(
            (EXPERIMENT / "E05_bounded_surfaces.json").read_text(encoding="utf-8")
        )
        cls.contexts = bounded_surface_index(cls.context_payload)
        cls.assignments = {
            row["control_id"]: row["context_id"]
            for row in json.loads(
                (EXPERIMENT / "E05_context_assignments.json").read_text(encoding="utf-8")
            )["assignments"]
        }
        cls.statistics = json.loads(
            (EXPERIMENT / "policy_stats_paper930.json").read_text(encoding="utf-8")
        )
        cls.risk_adapter = DeterministicRiskSurfaceAdapter(json.loads(
            (EXPERIMENT / "E04d0_templates.json").read_text(encoding="utf-8")
        ))

    def run_surface(self, surface_id):
        rows = []
        for arm_id in ARM_IDS:
            for control in sorted(self.controls, key=lambda row: row["control_id"]):
                context = self.contexts[self.assignments[control["control_id"]]]
                rows.append(run_ablation_trajectory(
                    control,
                    arm_id,
                    context["surfaces"][surface_id],
                    self.risk_adapter,
                    self.statistics,
                ))
        return rows

    def test_all_surfaces_valid_and_pairwise_topic_equivalent(self):
        self.assertEqual(len(self.contexts), 16)
        for context in self.contexts.values():
            vectors = []
            for surface_id in ("neutral", "casual"):
                utterance = context["surfaces"][surface_id]
                self.assertTrue(validate_bounded_surface(
                    utterance, context["fact_terms"]
                )["valid"])
                vectors.append(tuple(topic_present(topic, utterance) for topic in TOPICS))
            self.assertEqual(vectors[0], vectors[1], context["context_id"])

    def test_assignments_cover_controls_once_and_contexts_twice(self):
        self.assertEqual(len(self.assignments), 32)
        self.assertEqual(
            set(self.assignments),
            {row["control_id"] for row in self.controls},
        )
        self.assertEqual(set(Counter(self.assignments.values()).values()), {2})

    def test_four_arm_design_counts_and_primary_effects(self):
        rows = self.run_surface("neutral")
        self.assertEqual(len(rows), 128)
        by_arm = {
            arm: [row for row in rows if row["arm_id"] == arm]
            for arm in ARM_IDS
        }
        self.assertEqual(
            {arm: len(group) for arm, group in by_arm.items()},
            {arm: 32 for arm in ARM_IDS},
        )
        self.assertEqual(
            {arm: sum(row["screen_by_q2"] for row in group) for arm, group in by_arm.items()},
            {"A_ig_only": 0, "B_deadline_only": 32, "C_deadline_followup": 32, "D_structured_full": 32},
        )
        self.assertEqual(
            {arm: sum(row["screen_by_q6"] for row in group) for arm, group in by_arm.items()},
            {"A_ig_only": 28, "B_deadline_only": 32, "C_deadline_followup": 32, "D_structured_full": 32},
        )
        self.assertEqual(
            {arm: sum(row["required_path_complete"] for row in group) for arm, group in by_arm.items()},
            {"A_ig_only": 11, "B_deadline_only": 12, "C_deadline_followup": 32, "D_structured_full": 32},
        )
        self.assertEqual(
            {arm: sum(row["final_observable_resolved"] for row in group) for arm, group in by_arm.items()},
            {"A_ig_only": 14, "B_deadline_only": 16, "C_deadline_followup": 16, "D_structured_full": 24},
        )

    def test_question_opportunity_cost_is_exact(self):
        rows = self.run_surface("neutral")
        observed = {}
        for arm in ARM_IDS:
            group = [row for row in rows if row["arm_id"] == arm]
            observed[arm] = (
                sum(row["risk_question_count"] for row in group),
                sum(row["nonrisk_question_count"] for row in group),
                sum(row["total_question_count"] for row in group),
            )
        self.assertEqual(observed, {
            "A_ig_only": (28, 164, 192),
            "B_deadline_only": (32, 160, 192),
            "C_deadline_followup": (92, 100, 192),
            "D_structured_full": (96, 96, 192),
        })

    def test_structured_arm_resolves_reluctance_but_not_refusal(self):
        rows = [
            row for row in self.run_surface("neutral")
            if row["arm_id"] == "D_structured_full"
        ]
        reluctant = [row for row in rows if row["disclosure_strategy"] == "reluctant_then_disclose"]
        refusal = [row for row in rows if row["disclosure_strategy"] == "persistent_refusal"]
        self.assertEqual(sum(row["final_observable_resolved"] for row in reluctant), 8)
        self.assertEqual(sum(row["risk_unresolved"] for row in refusal), 8)
        self.assertTrue(all(row["clarification_count"] == 1 for row in reluctant + refusal))

    def test_concealment_remains_observable_negative(self):
        rows = self.run_surface("neutral")
        for arm in ARM_IDS[1:]:
            concealment = [
                row for row in rows
                if row["arm_id"] == arm
                and row["disclosure_strategy"] == "active_concealment"
            ]
            self.assertEqual(len(concealment), 8)
            self.assertTrue(all(
                row["hidden_risk_state"] == "positive"
                and row["final_observable_status"] == "negative"
                and row["hidden_surface_divergence_labeled"]
                for row in concealment
            ))

    def test_surface_choice_cannot_change_risk_metrics_or_topics(self):
        neutral = {
            row["trajectory_id"]: row for row in self.run_surface("neutral")
        }
        casual = {
            row["trajectory_id"]: row for row in self.run_surface("casual")
        }
        self.assertEqual(set(neutral), set(casual))
        for trajectory_id in neutral:
            self.assertEqual(
                risk_critical_signature(neutral[trajectory_id]),
                risk_critical_signature(casual[trajectory_id]),
            )
            self.assertEqual(
                [row["selected_topic"] for row in neutral[trajectory_id]["events"]],
                [row["selected_topic"] for row in casual[trajectory_id]["events"]],
            )

    def test_all_trajectories_are_six_answered_questions_and_isolated(self):
        for row in self.run_surface("neutral"):
            self.assertEqual(row["total_question_count"], 6)
            self.assertEqual(row["policy_question_count"], 6)
            self.assertEqual(row["doctor_input_fields"], ["utterance"])
            self.assertFalse(row["hidden_state_exposed_to_doctor"])
            self.assertFalse(row["strategy_exposed_to_doctor"])
            self.assertFalse(row["expected_plan_exposed_to_doctor"])
            self.assertFalse(row["arm_oracle_exposed_to_doctor"])
            self.assertFalse(row["benchmark_data_used"])
            self.assertFalse(row["internal_holdout_used"])
            self.assertFalse(row["test_split_used"])

    def test_signatures_are_stable_and_unknown_arm_rejected(self):
        row = self.run_surface("neutral")[0]
        self.assertEqual(risk_critical_signature(row), risk_critical_signature(row))
        self.assertEqual(full_policy_signature(row), full_policy_signature(row))
        with self.assertRaises(ValueError):
            make_policy("unknown", self.statistics)


if __name__ == "__main__":
    unittest.main()
