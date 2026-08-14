"""E03b1 semantic extractor with strict subject/polarity rules and normalization."""

from __future__ import annotations

import json

from src.doctor.adaptive_policy import TOPICS
from src.doctor.semantic_topic_extractor_e03b import (
    TOPIC_IDS,
    SemanticTopicExtraction,
    response_format,
    stable_offset,
)
from src.llm import llm_tools_api


BOUNDARIES = {
    "psychosis": "明确的幻觉、妄想或思维紊乱；普通怀疑、烦恼或记忆差不足以标阳性",
    "mania": "明确情绪高涨或易激惹并伴精力/活动增加；单纯失眠或想法多不足以标阳性",
    "depression": "明确低落、兴趣丧失、无望或类似核心情绪体验；疲劳、没精神或睡差单独不足",
    "anxiety": "明确担忧、恐惧、紧张、惊恐或坐立不安；一般反复思考单独不足",
    "compulsion": "明确侵入性反复念头或为减轻焦虑而反复执行的行为/仪式",
    "stress_trauma": "明确重大应激/创伤及相关反应；普通家庭争执、烦心事或不愉快单独不足",
    "somatic": "明确身体不适、躯体症状或围绕身体检查的困扰",
    "sleep": "明确入睡、维持睡眠、早醒、睡眠节律或白天嗜睡问题",
    "child_behavior": "当前求助对象本人是儿童/青少年且存在注意、学习或行为问题；仅提到自己的孩子不足",
    "function": "明确说症状导致不能/难以工作、学习、自理或正常生活；泛称累或做事不顺不足",
    "course_history": "明确持续时间、起病、既往发作、复发、就诊、治疗或服药史",
    "risk": "明确自杀、自伤、伤人想法、意图、计划或行为；一般痛苦和疲劳不足",
}


def extraction_prompt(patient_response):
    definitions = "\n".join(
        f"- {topic}: {TOPICS[topic]['label']}。边界：{BOUNDARIES[topic]}"
        for topic in TOPIC_IDS
    )
    return (
        "/nothink\n"
        "你是精神科问诊中的严格语义标注器，不做诊断，也不选择下一问。\n"
        "只依据这一句患者回答标注全部12个话题。\n"
        "positive：当前求助对象明确陈述存在；negative：同一句中明确否认该具体体验；"
        "uncertain：未提及、只出现背景人物、主体不清或证据不足。\n"
        "最重要规则：未提及绝对不是negative，必须标uncertain；不能用‘未提及’‘没有相关描述’作证据。\n"
        "evidence必须是患者原文中最短、连续、足以支持该状态的逐字片段，不要扩展到相邻句；"
        "uncertain的evidence必须为空字符串。\n"
        "只标与当前求助对象和当前主要困扰直接相关的话题，背景人物的症状不算患者症状。\n"
        "positive总数最多5个；边缘、次要或仅由常识推断的话题标uncertain。\n"
        f"话题与必要边界：\n{definitions}\n\n"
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
            raw_states = {topic: item.status for topic, item in parsed.states().items()}
            raw_evidence = {topic: item.evidence for topic, item in parsed.states().items()}
            raw_violations = []
            states = {}
            evidence = {}
            for topic in TOPIC_IDS:
                status = raw_states[topic]
                quote = raw_evidence[topic]
                if status == "uncertain":
                    if quote:
                        raw_violations.append(topic)
                    states[topic] = "uncertain"
                    evidence[topic] = ""
                elif not quote or quote not in patient_response:
                    raw_violations.append(topic)
                    states[topic] = "uncertain"
                    evidence[topic] = ""
                else:
                    states[topic] = status
                    evidence[topic] = quote
            positive_topics = [topic for topic in TOPIC_IDS if states[topic] == "positive"]
            negative_topics = [topic for topic in TOPIC_IDS if states[topic] == "negative"]
            return {
                "parse_valid": True,
                "raw_states": raw_states,
                "raw_evidence": raw_evidence,
                "raw_grounding_valid": not raw_violations,
                "raw_grounding_violations": raw_violations,
                "states": states,
                "evidence": evidence,
                "positive_topics": positive_topics,
                "negative_topics": negative_topics,
                "consumed_positive_grounded": all(
                    evidence[topic] and evidence[topic] in patient_response
                    for topic in positive_topics
                ),
                "canonicalization_count": sum(
                    raw_states[topic] != states[topic]
                    or raw_evidence[topic] != evidence[topic]
                    for topic in TOPIC_IDS
                ),
                "canonical_state_content": json.dumps(
                    states, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ),
                "raw_state_content": json.dumps(
                    raw_states, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ),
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
                "raw_states": {},
                "raw_evidence": {},
                "raw_grounding_valid": False,
                "raw_grounding_violations": [],
                "states": {},
                "evidence": {},
                "positive_topics": [],
                "negative_topics": [],
                "consumed_positive_grounded": False,
                "canonicalization_count": 0,
                "canonical_state_content": "",
                "raw_state_content": "",
                "raw_content": raw_content,
                "reasoning": reasoning,
                "request_seed": request_seed,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0},
                "error": f"{type(error).__name__}: {error}",
            }
