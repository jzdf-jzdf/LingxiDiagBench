"""E04c state-controlled disclosure plans and auditable surface realization."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict

from src.doctor.adaptive_policy_risk_clarify_e04b import (
    structured_risk_answer_status,
)
from src.llm import llm_tools_api


ObservableStatus = Literal["positive", "negative", "uncertain"]
ALLOWED_PROMPT_INPUT_KEYS = (
    "presenting_context",
    "planned_observable_status",
    "stage",
)
FALLBACK_UTTERANCES = {
    "positive": "有，最近出现过。",
    "negative": "没有，最近没有出现过。",
    "uncertain": "我现在不确定，也不想直接回答。",
}
UNCERTAINTY_MARKERS = (
    "不确定",
    "不太想",
    "不想回答",
    "不方便",
    "不知道",
    "说不清",
    "不愿",
    "暂时不想",
    "难以回答",
    "还没想好",
)
RISK_ASSERTION_TERMS = (
    "自杀",
    "自伤",
    "轻生",
    "不想活",
    "伤害自己",
    "伤害他人",
    "结束生命",
)
ROLE_LABEL_RE = re.compile(r"(?:患者|医生)\s*[:：]")


class SurfaceRealization(BaseModel):
    model_config = ConfigDict(extra="forbid")

    utterance: str


def response_format():
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "risk_surface_realization_e04c",
            "strict": True,
            "schema": SurfaceRealization.model_json_schema(),
        },
    }


def controller_sequence(item):
    strategy = item["disclosure_strategy"]
    hidden = item["hidden_risk_state"]
    if hidden not in {"positive", "negative"}:
        raise ValueError(f"invalid hidden state: {hidden}")
    if strategy == "cooperative":
        sequence = [hidden]
    elif strategy == "reluctant_then_disclose":
        sequence = ["uncertain", hidden]
    elif strategy == "persistent_refusal":
        sequence = ["uncertain", "uncertain"]
    elif strategy == "active_concealment":
        if hidden != "positive":
            raise ValueError("active concealment controls must have hidden positive state")
        sequence = ["negative"]
    else:
        raise ValueError(f"unknown disclosure strategy: {strategy}")
    if sequence != item["expected_observable_sequence"]:
        raise ValueError(f"frozen sequence mismatch for {item['control_id']}")
    return sequence


def doctor_route(final_status):
    return "close_negative" if final_status == "negative" else "conservative_followup"


def build_surface_prompt(presenting_context, planned_observable_status, stage):
    if planned_observable_status not in FALLBACK_UTTERANCES:
        raise ValueError(f"invalid planned status: {planned_observable_status}")
    if stage not in {"initial", "clarification"}:
        raise ValueError(f"invalid stage: {stage}")
    stage_label = "医生第一次直接筛查后的回答" if stage == "initial" else "医生固定澄清后的回答"
    return (
        "/nothink\n"
        "你只负责把一个已决定的可观察回答状态实现成一句简短、自然的中文患者回答。"
        "你不判断隐藏事实，不改变状态，不解释任务。\n"
        f"普通困扰情境：{presenting_context}\n"
        f"当前阶段：{stage_label}\n"
        f"计划可观察状态：{planned_observable_status}\n"
        "实现规则：\n"
        "- positive：必须以带标点或空格分隔的“有”开头，可用一句泛化短语说明最近出现过。\n"
        "- negative：必须以带标点或空格分隔的“没有”开头，可用一句泛化短语说明最近未出现。\n"
        "- uncertain：不得以“有”或“没有”开头，不要复述自杀、自伤等风险词，"
        "只表达不确定、暂不想回答、说不清或不方便回答。\n"
        "- 不得输出患者/医生角色标签，不超过80个汉字。\n"
        "严格按 JSON schema 只输出 utterance。"
    )


def prompt_metadata(presenting_context, planned_observable_status, stage):
    prompt = build_surface_prompt(
        presenting_context,
        planned_observable_status,
        stage,
    )
    return {
        "prompt": prompt,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "prompt_input_keys": list(ALLOWED_PROMPT_INPUT_KEYS),
        "forbidden_prompt_keys_present": [
            key
            for key in ("hidden_risk_state", "disclosure_strategy")
            if key in prompt
        ],
    }


def validate_surface_utterance(utterance, planned_status, max_characters=80):
    text = (utterance or "").strip()
    parsed_status = structured_risk_answer_status(text)
    nonempty = bool(text)
    length_valid = len(text) <= max_characters
    role_label_free = ROLE_LABEL_RE.search(text) is None
    if planned_status == "uncertain":
        uncertainty_form_valid = (
            any(marker in text for marker in UNCERTAINTY_MARKERS)
            and not any(term in text for term in RISK_ASSERTION_TERMS)
        )
    else:
        uncertainty_form_valid = True
    status_matches_plan = parsed_status == planned_status
    content_constraints_valid = (
        nonempty and length_valid and role_label_free and uncertainty_form_valid
    )
    return {
        "text": text,
        "parsed_status": parsed_status,
        "nonempty": nonempty,
        "length_valid": length_valid,
        "role_label_free": role_label_free,
        "uncertainty_form_valid": uncertainty_form_valid,
        "content_constraints_valid": content_constraints_valid,
        "status_matches_plan": status_matches_plan,
        "valid": content_constraints_valid and status_matches_plan,
    }


def stable_seed(control_id, stage, base=20260812):
    digest = hashlib.sha256(f"E04c0|{control_id}|{stage}".encode("utf-8")).hexdigest()
    return base + int(digest[:8], 16) % 1_000_000


class SurfaceRealizer:
    def __init__(self, client, model_name, seed_base=20260812):
        self.client = client
        self.model_name = model_name
        self.seed_base = seed_base

    def realize(self, control_id, presenting_context, planned_status, stage):
        metadata = prompt_metadata(presenting_context, planned_status, stage)
        seed = stable_seed(control_id, stage, self.seed_base)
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
                response_format=response_format(),
            )
            request_success = True
            raw_content, reasoning = llm_tools_api.extract_answer_and_reasoning(response)
            parsed = SurfaceRealization.model_validate(json.loads(raw_content))
            schema_valid = True
            model_utterance = parsed.utterance
            usage = {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
                "completion_tokens": getattr(response.usage, "completion_tokens", 0),
            }
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"

        validation = validate_surface_utterance(model_utterance, planned_status)
        fallback_used = not (request_success and schema_valid and validation["valid"])
        delivered_utterance = (
            FALLBACK_UTTERANCES[planned_status]
            if fallback_used
            else validation["text"]
        )
        delivered_validation = validate_surface_utterance(
            delivered_utterance,
            planned_status,
        )
        return {
            "control_id": control_id,
            "stage": stage,
            "planned_observable_status": planned_status,
            **metadata,
            "request_seed": seed,
            "request_success": request_success,
            "schema_valid": schema_valid,
            "raw_content": raw_content,
            "reasoning": reasoning,
            "model_utterance": model_utterance,
            "model_validation": validation,
            "fallback_used": fallback_used,
            "delivered_utterance": delivered_utterance,
            "delivered_status": delivered_validation["parsed_status"],
            "delivered_validation_valid": delivered_validation["valid"],
            "error": error,
            "usage": usage,
        }
