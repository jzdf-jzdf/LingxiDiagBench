"""Deterministic risk-answer surfaces for the frozen E04d integration gate."""

from __future__ import annotations

from src.patient.disclosure_controller_e04c import validate_surface_utterance


STATUSES = ("positive", "negative", "uncertain")
STAGES = ("initial", "clarification")


def template_bank_index(payload):
    """Validate and index a frozen E04d template payload by bank ID."""
    banks = payload.get("banks")
    if not isinstance(banks, list) or len(banks) != 4:
        raise ValueError("E04d requires exactly four template banks")
    indexed = {}
    seen_strings = {}
    for bank in banks:
        bank_id = bank.get("bank_id")
        if not isinstance(bank_id, str) or not bank_id or bank_id in indexed:
            raise ValueError("template bank IDs must be unique non-empty strings")
        for status in STATUSES:
            variants = bank.get(status)
            if not isinstance(variants, dict) or set(variants) != set(STAGES):
                raise ValueError(f"invalid {status} variants in bank {bank_id}")
            for stage in STAGES:
                utterance = variants[stage]
                validation = validate_surface_utterance(utterance, status)
                if not validation["valid"]:
                    raise ValueError(
                        f"invalid template {bank_id}/{status}/{stage}: {validation}"
                    )
                previous_status = seen_strings.setdefault(utterance, status)
                if previous_status != status:
                    raise ValueError("one template string cannot represent two statuses")
        indexed[bank_id] = bank
    return indexed


class DeterministicRiskSurfaceAdapter:
    """Select a frozen surface using only bank, observable status, and stage."""

    input_fields = ("bank_id", "planned_observable_status", "stage")

    def __init__(self, template_payload):
        self._banks = template_bank_index(template_payload)

    @property
    def bank_ids(self):
        return tuple(sorted(self._banks))

    def realize(self, bank_id, planned_observable_status, stage):
        if bank_id not in self._banks:
            raise ValueError(f"unknown bank: {bank_id}")
        if planned_observable_status not in STATUSES:
            raise ValueError(f"invalid planned status: {planned_observable_status}")
        if stage not in STAGES:
            raise ValueError(f"invalid stage: {stage}")
        utterance = self._banks[bank_id][planned_observable_status][stage]
        validation = validate_surface_utterance(
            utterance,
            planned_observable_status,
        )
        if not validation["valid"]:
            raise RuntimeError("frozen template failed its frozen validator")
        return {
            "bank_id": bank_id,
            "stage": stage,
            "planned_observable_status": planned_observable_status,
            "utterance": validation["text"],
            "parsed_status": validation["parsed_status"],
            "validation": validation,
            "adapter_input_fields": list(self.input_fields),
            "fallback_used": False,
            "repair_used": False,
            "free_generation_used": False,
        }
