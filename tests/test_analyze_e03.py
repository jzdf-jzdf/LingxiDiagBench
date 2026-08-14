import json
import unittest

from experiments.adaptive_20.analyze_e03 import (
    exact_mcnemar,
    first_target_topic,
    group_traces,
    shannon_entropy,
    target_topics,
)


class AnalyzeE03Test(unittest.TestCase):
    def test_trace_groups_split_on_zero_observations(self):
        traces = [
            {"questions_observed": 0, "selected_topic": "depression"},
            {"questions_observed": 1, "selected_topic": "anxiety"},
            {"questions_observed": 0, "selected_topic": "depression"},
            {"questions_observed": 1, "selected_topic": "sleep"},
        ]
        text = "\n".join(f"[Adaptive] {json.dumps(trace)}" for trace in traces)
        groups = group_traces(text)
        self.assertEqual(len(groups), 2)
        self.assertEqual([first_target_topic(group) for group in groups], ["depression", "depression"])

    def test_presenting_problem_is_not_a_target_topic(self):
        group = [
            {
                "questions_observed": 0,
                "reason_code": "open_intake",
                "selected_topic": "presenting_problem",
            },
            {
                "questions_observed": 1,
                "reason_code": "max_information_gain",
                "selected_topic": "sleep",
            },
        ]
        self.assertEqual(target_topics(group), ["sleep"])
        self.assertEqual(first_target_topic(group), "sleep")

    def test_entropy_known_values(self):
        self.assertAlmostEqual(shannon_entropy(["a", "a"]), 0.0)
        self.assertAlmostEqual(shannon_entropy(["a", "b"]), 1.0)

    def test_exact_mcnemar_counts_discordance(self):
        baseline = [
            {"sample_id": "1", "correct": False},
            {"sample_id": "2", "correct": True},
            {"sample_id": "3", "correct": True},
        ]
        intake = [
            {"sample_id": "1", "correct": True},
            {"sample_id": "2", "correct": False},
            {"sample_id": "3", "correct": True},
        ]
        result = exact_mcnemar(baseline, intake, "correct")
        self.assertEqual(result["baseline_wrong_intake_right"], 1)
        self.assertEqual(result["baseline_right_intake_wrong"], 1)
        self.assertEqual(result["discordant"], 2)
        self.assertEqual(result["two_sided_exact_p"], 1.0)


if __name__ == "__main__":
    unittest.main()
