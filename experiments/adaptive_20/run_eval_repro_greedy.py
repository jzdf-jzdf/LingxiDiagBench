#!/usr/bin/env python3
"""E02b adapter: E02 prompt-derived seed plus greedy verifier decoding."""

from evaluation import unified_doctor_eval
from experiments.adaptive_20 import run_eval_repro  # noqa: F401 - applies E02 patches


_seeded_verifier_init = unified_doctor_eval.DiagnosisVerifier.__init__


class _GreedyCompletions:
    def __init__(self, completions):
        self._completions = completions

    def create(self, **kwargs):
        kwargs["temperature"] = 0.0
        return self._completions.create(**kwargs)


def _greedy_verifier_init(self, *args, **kwargs):
    _seeded_verifier_init(self, *args, **kwargs)
    sdk_client = getattr(self.client, "client", None)
    if sdk_client is not None:
        sdk_client.chat.completions = _GreedyCompletions(sdk_client.chat.completions)


unified_doctor_eval.DiagnosisVerifier.__init__ = _greedy_verifier_init


if __name__ == "__main__":
    unified_doctor_eval.main()
