"""Doctor V2 with deterministic decoding for paired smoke experiments.

The interviewing policy is unchanged; only sampling parameters are frozen.
"""

import hashlib
import os

from src.doctor.doctor_v2 import Doctor as DoctorV2


class _DeterministicCompletions:
    def __init__(self, completions, seed):
        self._completions = completions
        self._seed = seed
        self._index = 0

    def create(self, **kwargs):
        kwargs["temperature"] = 0.0
        kwargs["seed"] = self._seed + self._index
        self._index += 1
        return self._completions.create(**kwargs)


class _ChatProxy:
    def __init__(self, chat, seed):
        self.completions = _DeterministicCompletions(chat.completions, seed)


class _ClientProxy:
    def __init__(self, client, seed):
        self.chat = _ChatProxy(client.chat, seed)


class Doctor(DoctorV2):
    def doctorbot_init(self, first_topic):
        super().doctorbot_init(first_topic)
        experiment_seed = int(os.getenv("EXPERIMENT_SEED", "20260812"))
        patient_id = str(self.patient_template.get("patient_id", "unknown"))
        offset = int(hashlib.sha256(patient_id.encode("utf-8")).hexdigest()[:8], 16)
        self.client = _ClientProxy(self.client, experiment_seed + offset)
