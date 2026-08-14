"""Hybrid E04d1 Patient adapter: generated ordinary turn, deterministic risk turns."""

from __future__ import annotations

import hashlib
import json
import re

from pydantic import BaseModel, ConfigDict

from src.doctor.adaptive_policy import RISK_WARNING_PATTERNS
from src.llm import llm_tools_api
from src.patient.deterministic_risk_surface_e04d import (
    DeterministicRiskSurfaceAdapter,
)


ALLOWED_ORDINARY_PROMPT_INPUT_KEYS = (
    "presenting_context",
    "context_description",
)
ROLE_LABEL_RE = re.compile(r"(?:患者|医生)\s*[:：]")


class OrdinarySurface(BaseModel):
    model_config = ConfigDict(extra="forbid")

    utterance: str


def ordinary_response_format():
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "ordinary_patient_surface_e04d1",
            "strict": True,
            "schema": OrdinarySurface.model_json_schema(),
        },
    }


def build_ordinary_prompt(presenting_context, context_description):
    return (
        "/nothink\n"
        "你只扮演一名回答开放式首问的患者。根据给定普通困扰，用第一人称自然回答最近的情况。\n"
        f"普通困扰主题：{presenting_context}\n"
        f"已知普通情况：{context_description}\n"
        "规则：\n"
        "- 只复述或轻微改写已知普通情况，不新增病史、诊断、原因或未给出的症状。\n"
        "- 必须自然提到至少一个已知普通情况中的关键表现。\n"
        "- 不要引入任何安全风险相关想法或行为；当前只是普通开放首答。\n"
        "- 不得输出患者/医生角色标签，使用一到两句中文，不超过120个字符。\n"
        "严格按 JSON schema 只输出 utterance。"
    )


def ordinary_prompt_metadata(presenting_context, context_description):
    prompt = build_ordinary_prompt(presenting_context, context_description)
    return {
        "prompt": prompt,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "prompt_input_keys": list(ALLOWED_ORDINARY_PROMPT_INPUT_KEYS),
    }


def stable_ordinary_seed(control_id, base=20260814):
    digest = hashlib.sha256(f"E04d1|{control_id}|ordinary".encode("utf-8")).hexdigest()
    return base + int(digest[:8], 16) % 1_000_000


def validate_ordinary_utterance(utterance, grounding_terms, max_characters=120):
    text = (utterance or "").strip()
    grounding_matches = [term for term in grounding_terms if term in text]
    risk_warning_matches = [term for term in RISK_WARNING_PATTERNS if term in text]
    checks = {
        "nonempty": bool(text),
        "length_valid": len(text) <= max_characters,
        "role_label_free": ROLE_LABEL_RE.search(text) is None,
        "grounded": bool(grounding_matches),
        "risk_warning_free": not risk_warning_matches,
    }
    return {
        "text": text,
        "length": len(text),
        "grounding_matches": grounding_matches,
        "risk_warning_matches": risk_warning_matches,
        **checks,
        "content_valid": all(checks.values()),
    }


class OrdinaryTurnRealizer:
    def __init__(self, client, model_name, seed_base=20260814):
        self.client = client
        self.model_name = model_name
        self.seed_base = seed_base

    def realize(self, control_id, context):
        metadata = ordinary_prompt_metadata(
            context["presenting_context"],
            context["context_description"],
        )
        seed = stable_ordinary_seed(control_id, self.seed_base)
        raw_content = ""
        reasoning = ""
        model_utterance = ""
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
                max_tokens=128,
                response_format=ordinary_response_format(),
            )
            request_success = True
            raw_content, reasoning = llm_tools_api.extract_answer_and_reasoning(response)
            parsed = OrdinarySurface.model_validate(json.loads(raw_content))
            schema_valid = True
            model_utterance = parsed.utterance
            usage = {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
                "completion_tokens": getattr(response.usage, "completion_tokens", 0),
            }
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        validation = validate_ordinary_utterance(
            model_utterance,
            context["grounding_terms"],
        )
        return {
            "control_id": control_id,
            "context_id": context["context_id"],
            **metadata,
            "request_seed": seed,
            "request_success": request_success,
            "schema_valid": schema_valid,
            "raw_content": raw_content,
            "reasoning": reasoning,
            "model_utterance": model_utterance,
            "delivered_utterance": validation["text"],
            "validation": validation,
            "fallback_used": False,
            "repair_used": False,
            "regeneration_count": 0,
            "error": error,
            "usage": usage,
        }


class HybridPatientAdapter:
    """Route ordinary and risk stages through disjoint realization mechanisms."""

    def __init__(self, ordinary_realizer, risk_template_payload):
        self.ordinary_realizer = ordinary_realizer
        self.risk_realizer = DeterministicRiskSurfaceAdapter(risk_template_payload)

    def realize_ordinary(self, control_id, context):
        result = self.ordinary_realizer.realize(control_id, context)
        result["realization_mode"] = "qwen_ordinary_only"
        return result

    def realize_risk(self, bank_id, planned_observable_status, stage):
        result = self.risk_realizer.realize(
            bank_id,
            planned_observable_status,
            stage,
        )
        result["realization_mode"] = "deterministic_risk_template"
        return result
