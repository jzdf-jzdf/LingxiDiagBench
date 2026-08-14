import unittest

from experiments.adaptive_20.analyze_e05 import (
    exact_mcnemar,
    paired_contrast,
    percentile_interval,
)


def rows(arm_id, values, metric):
    return {
        f"control_{index:02d}": {
            "arm_id": arm_id,
            metric: bool(value),
        }
        for index, value in enumerate(values, start=1)
    }


class AnalyzeE05Test(unittest.TestCase):
    def test_percentile_interval_uses_frozen_endpoint_rule(self):
        self.assertEqual(percentile_interval(list(range(100))), [2, 97])

    def test_exact_mcnemar_all_improve(self):
        result = exact_mcnemar([False] * 8, [True] * 8)
        self.assertEqual(result["left_only"], 0)
        self.assertEqual(result["right_only"], 8)
        self.assertEqual(result["discordant"], 8)
        self.assertEqual(result["p_value_two_sided"], 0.0078125)

    def test_exact_mcnemar_no_discordance(self):
        result = exact_mcnemar([False, True], [False, True])
        self.assertEqual(result["discordant"], 0)
        self.assertEqual(result["p_value_two_sided"], 1.0)

    def test_frozen_B_minus_A_q2_contrast(self):
        left = rows("A_ig_only", [False] * 32, "screen_by_q2")
        right = rows("B_deadline_only", [True] * 32, "screen_by_q2")
        result = paired_contrast(left, right, "screen_by_q2")
        self.assertEqual(result["paired_gain"], 1.0)
        self.assertEqual(result["bootstrap_percentile_95_ci"], [1.0, 1.0])
        self.assertEqual(
            result["mcnemar_exact"]["p_value_two_sided"],
            4.656612873077393e-10,
        )

    def test_frozen_C_minus_B_path_contrast(self):
        left = rows(
            "B_deadline_only", [True] * 12 + [False] * 20, "required_path_complete"
        )
        right = rows(
            "C_deadline_followup", [True] * 32, "required_path_complete"
        )
        result = paired_contrast(left, right, "required_path_complete")
        self.assertEqual(result["paired_gain"], 0.625)
        self.assertEqual(result["bootstrap_percentile_95_ci"], [0.46875, 0.78125])
        self.assertEqual(
            result["mcnemar_exact"]["p_value_two_sided"],
            1.9073486328125e-06,
        )

    def test_frozen_D_minus_C_resolution_contrast(self):
        left = rows(
            "C_deadline_followup", [True] * 16 + [False] * 16,
            "final_observable_resolved",
        )
        right = rows(
            "D_structured_full", [True] * 24 + [False] * 8,
            "final_observable_resolved",
        )
        result = paired_contrast(left, right, "final_observable_resolved")
        self.assertEqual(result["paired_gain"], 0.25)
        self.assertEqual(result["bootstrap_percentile_95_ci"], [0.09375, 0.40625])
        self.assertEqual(
            result["mcnemar_exact"]["p_value_two_sided"],
            0.0078125,
        )


if __name__ == "__main__":
    unittest.main()
