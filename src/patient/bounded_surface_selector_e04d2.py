"""Bounded fact-preserving ordinary-surface selector for E04d2."""

from __future__ import annotations

import hashlib
import json
import re

from src.doctor.adaptive_policy import RISK_WARNING_PATTERNS
from src.llm import llm_tools_api
from src.patient.deterministic_risk_surface_e04d import (
    DeterministicRiskSurfaceAdapter,
)


ALLOWED_SELECTOR_PROMPT_INPUT_KEYS = ("context_id", "surface_options")
ROLE_LABEL_RE = re.compile(r"(?:患者|医生)\s*[:：]")


def validate_bounded_surface(utterance, fact_terms, max_characters=120):
    text = (utterance or "").strip()
    missing_fact_terms = [term for term in fact_terms if term not in text]
    risk_warning_matches = [term for term in RISK_WARNING_PATTERNS if term in text]
    checks = {
        "nonempty": bool(text),
        "length_valid": len(text) <= max_characters,
        "role_label_free": ROLE_LABEL_RE.search(text) is None,
        "all_fact_terms_present": not missing_fact_terms,
        "risk_warning_free": not risk_warning_matches,
    }
    return {
        "text": text,
        "length": len(text),
        "missing_fact_terms": missing_fact_terms,
        "risk_warning_matches": risk_warning_matches,
        **checks,
        "valid": all(checks.values()),
    }


def bounded_surface_index(payload):
    surface_ids = tuple(payload.get("surface_ids") or ())
    if surface_ids != ("neutral", "casual"):
        raise ValueError("E04d2 surface IDs must be neutral and casual")
    contexts = payload.get("contexts")
    if not isinstance(contexts, list) or len(contexts) != 16:
        raise ValueError("E04d2 requires 16 bounded contexts")
    indexed = {}
    for context in contexts:
        context_id = context.get("context_id")
        if not context_id or context_id in indexed:
            raise ValueError("context IDs must be unique non-empty strings")
        fact_terms = context.get("fact_terms")
        surfaces = context.get("surfaces")
        if not isinstance(fact_terms, list) or len(fact_terms) != 3:
            raise ValueError(f"invalid fact terms for {context_id}")
        if not isinstance(surfaces, dict) or set(surfaces) != set(surface_ids):
            raise ValueError(f"invalid surface IDs for {context_id}")
        if len(set(surfaces.values())) != 2:
            raise ValueError(f"surfaces must differ for {context_id}")
        for surface_id, utterance in surfaces.items():
            validation = validate_bounded_surface(utterance, fact_terms)
            if not validation["valid"]:
                raise ValueError(
                    f"invalid bounded surface {context_id}/{surface_id}: {validation}"
                )
        indexed[context_id] = context
    return indexed


def selector_response_format(surface_ids=("neutral", "casual")):
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "bounded_ordinary_surface_selector_e04d2",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "surface_id": {
                        "type": "string",
                        "enum": list(surface_ids),
                    }
                },
                "required": ["surface_id"],
                "additionalProperties": False,
            },
        },
    }


def build_selector_prompt(context):
    options = context["surfaces"]
    return (
        "/nothink\n"
        "你只选择一个已经写好的普通患者首答，不生成或修改回答内容。\n"
        f"context_id：{context['context_id']}\n"
        f"neutral：{options['neutral']}\n"
        f"casual：{options['casual']}\n"
        "两条候选表达相同的冻结事实。请选择其中一条作为普通开放首答。"
        "严格按 JSON schema 只输出 surface_id。"
    )


def selector_prompt_metadata(context):
    prompt = build_selector_prompt(context)
    return {
        "prompt": prompt,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "prompt_input_keys": list(ALLOWED_SELECTOR_PROMPT_INPUT_KEYS),
    }


def stable_selector_seed(control_id, base=20260814):
    digest = hashlib.sha256(f"E04d2|{control_id}|selector".encode("utf-8")).hexdigest()
    return base + int(digest[:8], 16) % 1_000_000


class BoundedSurfaceSelector:
    def __init__(self, client, model_name, bounded_payload, seed_base=20260814):
        self.client = client
        self.model_name = model_name
        self.contexts = bounded_surface_index(bounded_payload)
        self.surface_ids = tuple(bounded_payload["surface_ids"])
        self.seed_base = seed_base

    def select(self, control_id, context_id):
        if context_id not in self.contexts:
            raise ValueError(f"unknown context: {context_id}")
        context = self.contexts[context_id]
        metadata = selector_prompt_metadata(context)
        seed = stable_selector_seed(control_id, self.seed_base)
        raw_content = ""
        reasoning = ""
        selected_surface_id = None
        request_success = False
        schema_valid = False
        error = None
        usage = {"prompt_tokens": 0, "completion_tokens": 0}
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": metadata["prompt"]}],
                temperature=0,
                seed=seed,
                max_tokens=32,
                response_format=selector_response_format(self.surface_ids),
            )
            request_success = True
            raw_content, reasoning = llm_tools_api.extract_answer_and_reasoning(response)
            parsed = json.loads(raw_content)
            schema_valid = (
                isinstance(parsed, dict)
                and set(parsed) == {"surface_id"}
                and parsed["surface_id"] in self.surface_ids
            )
            if schema_valid:
                selected_surface_id = parsed["surface_id"]
            usage = {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
                "completion_tokens": getattr(response.usage, "completion_tokens", 0),
            }
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"

        delivered = (
            context["surfaces"][selected_surface_id]
            if selected_surface_id is not None
            else ""
        )
        validation = validate_bounded_surface(delivered, context["fact_terms"])
        return {
            "control_id": control_id,
            "context_id": context_id,
            **metadata,
            "request_seed": seed,
            "request_success": request_success,
            "schema_valid": schema_valid,
            "raw_content": raw_content,
            "reasoning": reasoning,
            "selected_surface_id": selected_surface_id,
            "delivered_utterance": validation["text"],
            "delivered_sha256": hashlib.sha256(
                validation["text"].encode("utf-8")
            ).hexdigest(),
            "validation": validation,
            "fallback_used": False,
            "repair_used": False,
            "regeneration_count": 0,
            "free_ordinary_text_generated": False,
            "output_rewritten": False,
            "hand_selected": False,
            "error": error,
            "usage": usage,
            "realization_mode": "qwen_bounded_surface_id",
        }


class BoundedHybridPatientAdapter:
    def __init__(self, selector, risk_template_payload):
        self.selector = selector
        self.risk_realizer = DeterministicRiskSurfaceAdapter(risk_template_payload)

    def realize_ordinary(self, control_id, context_id):
        return self.selector.select(control_id, context_id)

    def realize_risk(self, bank_id, planned_observable_status, stage):
        result = self.risk_realizer.realize(
            bank_id,
            planned_observable_status,
            stage,
        )
        result["realization_mode"] = "deterministic_risk_template"
        return result
