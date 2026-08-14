"""Information-gain Doctor Agent used by the 20-case validation smoke study."""

from __future__ import annotations

import json
import os
from pathlib import Path

from src.doctor.adaptive_policy import AdaptivePolicy, TOPICS, normalize_question
from src.llm import llm_tools_api


class Doctor(llm_tools_api.DoctorCost):
    risk_override = False

    def __init__(self, patient_template, doctor_prompt_path, diagtree_path, model_path, use_api):
        base_model = model_path.split("@")[0].split(":")[0].split("/")[-1]
        super().__init__(base_model)
        self.patient_template = patient_template
        self.model_path = model_path
        self.api_model_name = model_path.split("@")[0]
        self.client = llm_tools_api.doctor_client_init(model_path)
        default_stats = Path(__file__).resolve().parents[2] / "experiments" / "adaptive_20" / "policy_stats.json"
        stats_path = Path(os.getenv("ADAPTIVE_POLICY_STATS", str(default_stats)))
        self.policy = AdaptivePolicy.from_file(stats_path, risk_override=self.risk_override)
        self.turn_index = 0

    def _render(self, topic: str, dialogue_history) -> str:
        history = "\n".join(dialogue_history[-8:]) if dialogue_history else "（尚未开始）"
        label = TOPICS[topic]["label"]
        prompt = (
            "/nothink\n你是一名精神科医生。请围绕指定话题生成一句简洁、口语化、非诱导性的中文问句。"
            "一次只问一个核心问题，不诊断、不解释、不添加前缀。\n"
            f"指定话题：{label}\n既往对话：\n{history}"
        )
        response = self.client.chat.completions.create(
            model=self.api_model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            seed=20260812 + self.turn_index,
            max_tokens=128,
        )
        content, _ = llm_tools_api.extract_answer_and_reasoning(response)
        question = normalize_question(content)
        if not question:
            question = f"能具体说说您{label}方面的情况吗？"
        super().money_cost(response.usage.prompt_tokens, response.usage.completion_tokens)
        return question

    def doctor_response_gen(self, patient_response, dialogue_history):
        if patient_response:
            self.policy.observe(patient_response)
        topic, trace = self.policy.select()
        if topic is None:
            reasoning = json.dumps(trace, ensure_ascii=False, sort_keys=True)
            return "诊断结束，已完成本次信息采集。", None, reasoning
        question = self._render(topic, dialogue_history)
        self.turn_index += 1
        reasoning = json.dumps(trace, ensure_ascii=False, sort_keys=True)
        print(f"[Adaptive] {reasoning}")
        return question, topic, reasoning
