#!/usr/bin/env python3
"""Paper-iteration evaluator adapter with deterministic RNG and verifier requests."""

import hashlib
import os
import random
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from evaluation import unified_doctor_eval
from src.patient.patient_v3det import Patient as DeterministicPatientV3


EXPERIMENT_SEED = int(os.getenv("EXPERIMENT_SEED", "20260812"))


def stable_offset(text):
    return int(hashlib.sha256(str(text).encode("utf-8")).hexdigest()[:8], 16)


_official_patient_loader = unified_doctor_eval._load_patient_class
_official_generate = unified_doctor_eval.generate_conversation
_official_verifier_init = unified_doctor_eval.DiagnosisVerifier.__init__


def _experiment_patient_loader(version):
    if version == "v3det":
        return DeterministicPatientV3
    return _official_patient_loader(version)


def _deterministic_generate(sample, *args, **kwargs):
    patient_id = sample.get("patient_id", "unknown")
    random.seed(EXPERIMENT_SEED + stable_offset(patient_id))
    return _official_generate(sample, *args, **kwargs)


class _SeededCompletions:
    def __init__(self, completions, seed):
        self._completions = completions
        self._seed = seed

    def create(self, **kwargs):
        # The seed is derived from the full prompt, so it is invariant to call order.
        messages = kwargs.get("messages", [])
        kwargs["seed"] = self._seed + stable_offset(repr(messages))
        return self._completions.create(**kwargs)


class _SeededChat:
    def __init__(self, chat, seed):
        self.completions = _SeededCompletions(chat.completions, seed)


class _SeededSDKClient:
    def __init__(self, client, seed):
        self.chat = _SeededChat(client.chat, seed)


def _deterministic_verifier_init(self, *args, **kwargs):
    _official_verifier_init(self, *args, **kwargs)
    wrapped = getattr(self.client, "client", None)
    if wrapped is not None:
        self.client.client = _SeededSDKClient(wrapped, EXPERIMENT_SEED + 700000)


unified_doctor_eval._load_patient_class = _experiment_patient_loader
unified_doctor_eval.generate_conversation = _deterministic_generate
unified_doctor_eval.DiagnosisVerifier.__init__ = _deterministic_verifier_init
if "v3det" not in unified_doctor_eval.PATIENT_VERSION_CHOICES:
    unified_doctor_eval.PATIENT_VERSION_CHOICES.append("v3det")


if __name__ == "__main__":
    unified_doctor_eval.main()
