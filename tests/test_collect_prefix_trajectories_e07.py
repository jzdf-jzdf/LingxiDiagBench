import unittest

from experiments.adaptive_20.collect_prefix_trajectories_e07 import (
    SelectionSnapshot,
    TextGeneration,
    TokenUsage,
    VerifierEndpoint,
    collect_case_trajectory,
)
from experiments.adaptive_20.replay_stopping_e07 import StopRule, replay_stop


class FakeDoctor:
    def __init__(self, *, terminal_risk="observable_negative", stop_after=None):
        self.calls = []
        self.terminal_risk = terminal_risk
        self.stop_after = stop_after
        self.topics = ("depression", "risk", "sleep", "function", "mania", "anxiety")

    def select(self, patient_response):
        self.calls.append(patient_response)
        observed = len(self.calls) - 1
        next_topic = self.topics[observed] if observed < len(self.topics) else None
        if self.stop_after is not None and observed >= self.stop_after:
            next_topic = None
        confidence = 0.60 + 0.05 * observed
        posterior = {
            "F32": confidence,
            "F41": 1.0 - confidence,
        }
        if observed < 2:
            risk_state = "incomplete"
            risk_closed = False
        elif observed == 6:
            risk_state = self.terminal_risk
            risk_closed = self.terminal_risk != "incomplete"
        else:
            risk_state = "observable_negative"
            risk_closed = True
        return SelectionSnapshot(
            questions_observed=observed,
            posterior=posterior,
            confidence=confidence,
            best_information_gain=max(0.0, 0.06 - 0.01 * observed),
            top_diagnosis="F32",
            next_topic=next_topic,
            reason_code="max_information_gain" if next_topic else "complete_trace",
            visible_risk_state=risk_state,
            risk_path_closed=risk_closed,
            raw_trace={"observed": observed},
        )


def render_question(topic, dialogue):
    return TextGeneration(
        f"关于{topic}的问题？",
        TokenUsage(prompt_tokens=len(dialogue) + 1, completion_tokens=2),
    )


def answer_question(topic, question, dialogue):
    return TextGeneration(
        f"关于{topic}的回答",
        TokenUsage(prompt_tokens=len(dialogue) + 2, completion_tokens=3),
    )


def verifier_with(label):
    calls = []

    def verify(dialogue):
        calls.append(dialogue)
        return VerifierEndpoint(label, TokenUsage(4, 1))

    verify.calls = calls
    return verify


class CollectPrefixTrajectoriesE07Test(unittest.TestCase):
    def collect(self, doctor=None, verifier=None):
        doctor = doctor or FakeDoctor()
        verifier = verifier or verifier_with("Depression")
        trajectory = collect_case_trajectory(
            case_id="case-001",
            truth_4class="Depression",
            select_after_observation=doctor.select,
            render_question=render_question,
            answer_question=answer_question,
            verify_prefix=verifier,
            is_ordinary_topic=lambda topic: topic != "risk",
        )
        return doctor, verifier, trajectory

    def test_collects_six_prefixes_with_one_unrendered_final_selection(self):
        doctor, verifier, trajectory = self.collect()
        self.assertEqual(len(doctor.calls), 7)
        self.assertEqual(len(verifier.calls), 6)
        self.assertEqual(len(trajectory.prefixes), 6)
        self.assertEqual(
            [row.total_questions for row in trajectory.prefixes],
            [1, 2, 3, 4, 5, 6],
        )
        self.assertEqual(trajectory.prefixes[-1].ordinary_questions, 5)
        self.assertFalse(
            trajectory.prefixes[0].selection_after_answer.diagnostic_stop_eligible
        )
        self.assertTrue(
            trajectory.prefixes[1].selection_after_answer.diagnostic_stop_eligible
        )
        self.assertEqual(
            trajectory.terminal_disposition, "diagnostic_replay_candidate"
        )
        self.assertEqual(len(trajectory.replay_prefixes()), 6)
        self.assertEqual(
            len(trajectory.prefixes[-1].dialogue_prefix), 12
        )
        self.assertEqual(
            trajectory.prefixes[-1].cumulative_generation_tokens, 108
        )
        self.assertEqual(
            trajectory.prefixes[-1].cumulative_verifier_tokens, 30
        )
        self.assertEqual(
            trajectory.replay_prefixes()[-1].cumulative_tokens, 108
        )

    def test_verifier_changes_neither_dialogue_nor_stop_prefix(self):
        _, _, first = self.collect(verifier=verifier_with("Depression"))
        _, _, second = self.collect(verifier=verifier_with("Others"))
        self.assertEqual(
            [row.dialogue_prefix for row in first.prefixes],
            [row.dialogue_prefix for row in second.prefixes],
        )
        rule = StopRule(
            "S1", min_ordinary_questions=1, confidence_threshold=0.65
        )
        first_stop = replay_stop(first.replay_prefixes(), rule)
        second_stop = replay_stop(second.replay_prefixes(), rule)
        self.assertEqual(first_stop.chosen_prefix.total_questions, 2)
        self.assertEqual(
            first_stop.chosen_prefix.total_questions,
            second_stop.chosen_prefix.total_questions,
        )

    def test_positive_terminal_path_is_not_forced_into_diagnostic_replay(self):
        doctor = FakeDoctor(terminal_risk="observable_positive")
        _, _, trajectory = self.collect(doctor=doctor)
        self.assertEqual(trajectory.terminal_disposition, "escalate_positive_risk")
        with self.assertRaisesRegex(ValueError, "cannot enter"):
            trajectory.replay_prefixes()

    def test_internal_early_stop_fails_closed_before_question_rendering(self):
        doctor = FakeDoctor(stop_after=3)
        with self.assertRaisesRegex(ValueError, "disable internal"):
            self.collect(doctor=doctor)
        self.assertEqual(len(doctor.calls), 4)

    def test_artifact_hash_excludes_only_its_own_field(self):
        _, _, trajectory = self.collect()
        payload = trajectory.to_dict()
        digest = payload.pop("artifact_sha256_excluding_this_field")
        import hashlib
        import json
        canonical = json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), digest)
        self.assertEqual(payload["truth_4class_evaluation_only"], "Depression")
        self.assertIn("verifier_evaluation_only", payload["prefixes"][0])


if __name__ == "__main__":
    unittest.main()
