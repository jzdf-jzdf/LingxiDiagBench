import unittest

from experiments.adaptive_20.run_eval_repro import _SeededCompletions, stable_offset


class _FakeCompletions:
    def __init__(self):
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return kwargs


class ReproAdapterTest(unittest.TestCase):
    def test_stable_offset(self):
        self.assertEqual(stable_offset("patient-1"), stable_offset("patient-1"))
        self.assertNotEqual(stable_offset("patient-1"), stable_offset("patient-2"))

    def test_offset_is_nonnegative_int(self):
        value = stable_offset("messages")
        self.assertIsInstance(value, int)
        self.assertGreaterEqual(value, 0)

    def test_seed_is_prompt_derived_and_call_order_invariant(self):
        fake = _FakeCompletions()
        wrapped = _SeededCompletions(fake, 1000)
        messages = [{"role": "user", "content": "same prompt"}]
        wrapped.create(messages=messages, temperature=0.6)
        first_seed = fake.kwargs["seed"]
        wrapped.create(messages=[{"role": "user", "content": "other"}])
        wrapped.create(messages=messages, temperature=0.6)
        self.assertEqual(fake.kwargs["seed"], first_seed)

    def test_different_prompts_receive_different_seeds(self):
        fake = _FakeCompletions()
        wrapped = _SeededCompletions(fake, 1000)
        wrapped.create(messages=[{"role": "user", "content": "a"}])
        first_seed = fake.kwargs["seed"]
        wrapped.create(messages=[{"role": "user", "content": "b"}])
        self.assertNotEqual(fake.kwargs["seed"], first_seed)


if __name__ == "__main__":
    unittest.main()
