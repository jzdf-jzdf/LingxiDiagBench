"""Patient V3 with per-case deterministic randomness for paired experiments."""

import hashlib
import os
import random

from src.patient.patient_v3 import Patient as PatientV3


class _DeterministicCompletions:
    def __init__(self, completions, seed):
        self._completions = completions
        self._seed = seed
        self._index = 0

    def create(self, **kwargs):
        kwargs["temperature"] = 0.1
        kwargs["seed"] = self._seed + self._index
        self._index += 1
        return self._completions.create(**kwargs)


class _ChatProxy:
    def __init__(self, chat, seed):
        self.completions = _DeterministicCompletions(chat.completions, seed)


class _ClientProxy:
    def __init__(self, client, seed):
        self.chat = _ChatProxy(client.chat, seed)


class Patient(PatientV3):
    def __init__(self, patient_template, model_path, use_api):
        super().__init__(patient_template, model_path, use_api)
        experiment_seed = int(os.getenv("EXPERIMENT_SEED", "20260812"))
        patient_id = str(patient_template.get("patient_id", "unknown"))
        offset = int(hashlib.sha256(patient_id.encode("utf-8")).hexdigest()[:8], 16)
        self._experiment_seed = experiment_seed + offset
        self._turn_index = 0

    def patientbot_init(self):
        super().patientbot_init()
        self.client = _ClientProxy(self.client, self._experiment_seed)

    def patient_response_gen(self, current_topic, dialogue_history, current_doctor_question=None):
        # Patient V3's response-length sampler uses Python's global RNG.
        # Runs are serial, so resetting it per case/turn is deterministic.
        random.seed(self._experiment_seed + self._turn_index)
        self._turn_index += 1
        return super().patient_response_gen(current_topic, dialogue_history, current_doctor_question)
