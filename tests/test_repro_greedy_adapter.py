import unittest

from experiments.adaptive_20.run_eval_repro import _SeededCompletions
from experiments.adaptive_20.run_eval_repro_greedy import _GreedyCompletions


class _FakeCompletions:
    def __init__(self):
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return kwargs


class GreedyReproAdapterTest(unittest.TestCase):
    def test_temperature_is_forced_to_zero_and_seed_is_retained(self):
        fake = _FakeCompletions()
        wrapped = _GreedyCompletions(_SeededCompletions(fake, 1000))
        wrapped.create(
            messages=[{"role": "user", "content": "prompt"}],
            temperature=0.6,
        )
        self.assertEqual(fake.kwargs["temperature"], 0.0)
        self.assertIn("seed", fake.kwargs)


if __name__ == "__main__":
    unittest.main()
