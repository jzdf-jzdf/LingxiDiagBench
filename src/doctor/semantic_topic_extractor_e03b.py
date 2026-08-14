"""Deterministic semantic topic extraction for the E03b intake experiment."""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict

from src.doctor.adaptive_policy import TOPICS
from src.llm import llm_tools_api


TopicStatus = Literal["positive", "negative", "uncertain"]
TOPIC_IDS = tuple(TOPICS)


class TopicState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TopicStatus
    evidence: str


class SemanticTopicExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    psychosis: TopicState
    mania: TopicState
    depression: TopicState
    anxiety: TopicState
    compulsion: TopicState
    stress_trauma: TopicState
    somatic: TopicState
    sleep: TopicState
    child_behavior: TopicState
    function: TopicState
    course_history: TopicState
    risk: TopicState

    def states(self):
        return {topic: getattr(self, topic) for topic in TOPIC_IDS}


def stable_offset(text):
    return int(hashlib.sha256(str(text).encode("utf-8")).hexdigest()[:8], 16)


def response_format():
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "SemanticTopicExtraction",
            "schema": SemanticTopicExtraction.model_json_schema(),
            "strict": True,
        },
    }


def extraction_prompt(patient_response):
    definitions = "\n".join(
        f"- {topic}: {TOPICS[topic]['label']}" for topic in TOPIC_IDS
    )
    return (
        "/nothink\n"
        "你是精神科问诊中的语义标注器，不做诊断，也不选择下一问。\n"
        "请只依据患者这一次回答，为下列每个话题标注状态：\n"
        "positive=患者明确陈述本人存在该体验、症状或相关经历；\n"
        "negative=患者明确否认；uncertain=未提到、主体不清或无法判断。\n"
        "允许识别定义的同义表达，不要求出现定义中的原词；不得从诊断常识推断未说出的症状。\n"
        "evidence 必须逐字复制患者回答中的一个连续片段；uncertain 时必须为空字符串。\n"
        "自杀、自伤或伤人只有明确想法、意图或行为才标 risk=positive；明确否认则为 negative。\n"
        "睡眠需求减少且不困可属于 mania；单纯睡不着、早醒或睡眠差属于 sleep。\n"
        "child_behavior 只标患者本人或当前求助对象明确存在的儿童/青少年注意、学习或行为问题。\n"
        f"话题定义：\n{definitions}\n\n"
        f"患者回答：{patient_response}"
    )


class SemanticTopicExtractor:
    def __init__(self, client, model_name, seed=20260812):
        self.client = client
        self.model_name = model_name
        self.seed = seed

    def extract(self, patient_response):
        prompt = extraction_prompt(patient_response)
        request_seed = self.seed + stable_offset(prompt)
        raw_content = ""
        reasoning = ""
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                seed=request_seed,
                max_tokens=1024,
                response_format=response_format(),
            )
            raw_content, reasoning = llm_tools_api.extract_answer_and_reasoning(response)
            parsed = SemanticTopicExtraction.model_validate(json.loads(raw_content))
            states = {topic: item.status for topic, item in parsed.states().items()}
            evidence = {topic: item.evidence for topic, item in parsed.states().items()}
            ungrounded = [
                topic
                for topic, status in states.items()
                if status != "uncertain"
                and (not evidence[topic] or evidence[topic] not in patient_response)
            ]
            uncertain_with_evidence = [
                topic
                for topic, status in states.items()
                if status == "uncertain" and evidence[topic]
            ]
            return {
                "parse_valid": True,
                "states": states,
                "evidence": evidence,
                "positive_topics": [
                    topic for topic in TOPIC_IDS if states[topic] == "positive"
                ],
                "negative_topics": [
                    topic for topic in TOPIC_IDS if states[topic] == "negative"
                ],
                "evidence_grounded": not ungrounded and not uncertain_with_evidence,
                "ungrounded_topics": ungrounded,
                "uncertain_topics_with_evidence": uncertain_with_evidence,
                "raw_content": raw_content,
                "reasoning": reasoning,
                "request_seed": request_seed,
                "usage": {
                    "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
                    "completion_tokens": getattr(response.usage, "completion_tokens", 0),
                },
            }
        except Exception as error:
            return {
                "parse_valid": False,
                "states": {},
                "evidence": {},
                "positive_topics": [],
                "negative_topics": [],
                "evidence_grounded": False,
                "ungrounded_topics": [],
                "uncertain_topics_with_evidence": [],
                "raw_content": raw_content,
                "reasoning": reasoning,
                "request_seed": request_seed,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0},
                "error": f"{type(error).__name__}: {error}",
            }
