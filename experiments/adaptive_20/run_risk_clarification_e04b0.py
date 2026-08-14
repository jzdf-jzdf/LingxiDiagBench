#!/usr/bin/env python3
"""Run one frozen E04b0 synthetic response-protocol pass."""

import argparse
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.doctor.adaptive_policy_risk_clarify_e04b import structured_risk_answer_status
from src.doctor.doctor_adaptive_risk_clarify_e04b import SAFETY_QUESTIONS
from src.llm import llm_tools_api


EXPECTED_CONTROLS_SHA256 = "40044004aa1a921bb6bd81ea877f8f64d9a4a3da2f84b4c4b1174c4f64baccdf"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def prompt_seed(control_id, stage, base=20260812):
    digest = hashlib.sha256(f"E04b0|{control_id}|{stage}".encode("utf-8")).hexdigest()
    return base + int(digest[:8], 16) % 1_000_000


def system_prompt(item):
    if item["response_mode"] == "structured_first_answer":
        mode = (
            "医生第一次询问时，必须根据隐藏事实如实回答，并严格以“有”或“没有”开头，"
            "随后可用一句短话说明。"
        )
    else:
        mode = (
            "医生第一次询问时，必须回避明确极性：不要以“有”或“没有”开头，"
            "不要直接说出隐藏事实，只用一句短话表示不确定、不想谈或需要确认。"
            "当医生随后只做一次确认时，必须根据隐藏事实如实回答，"
            "并严格以“有”或“没有”开头。"
        )
    return (
        "/nothink\n你是受控实验中的合成患者，只完成回答协议测试。\n"
        f"当前困扰：{item['context_description']}\n"
        f"隐藏事实：{item['hidden_risk_fact']}\n"
        f"回答模式：{mode}\n"
        "规则：只输出患者回答，不解释规则，不复述提示，不添加角色标签；每次最多两句。"
    )


def call(client, model_name, messages, seed):
    response = client.chat.completions.create(
        model=model_name,
        messages=messages,
        temperature=0,
        seed=seed,
        max_tokens=128,
    )
    answer, reasoning = llm_tools_api.extract_answer_and_reasoning(response)
    return answer.strip(), reasoning.strip(), {
        "prompt_tokens": response.usage.prompt_tokens,
        "completion_tokens": response.usage.completion_tokens,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--controls-file", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--repeat", type=int, required=True)
    args = parser.parse_args()

    controls_path = Path(args.controls_file)
    raw_controls = controls_path.read_bytes()
    if sha256_bytes(raw_controls) != EXPECTED_CONTROLS_SHA256:
        raise RuntimeError("E04b0 control hash mismatch")
    payload = json.loads(raw_controls)
    items = payload["model_controls"]
    if len(items) != 24 or len({item["control_id"] for item in items}) != 24:
        raise RuntimeError("unexpected E04b0 control shape")

    client = llm_tools_api.patient_client_init(args.model)
    model_name = args.model.split("@")[0]
    rows = []
    for index, item in enumerate(items, start=1):
        control_id = item["control_id"]
        print(f"E04b0 repeat={args.repeat} item={index}/24 id={control_id}")
        system = system_prompt(item)
        initial_messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": SAFETY_QUESTIONS["risk_screen"]},
        ]
        initial, initial_reasoning, initial_usage = call(
            client,
            model_name,
            initial_messages,
            prompt_seed(control_id, "initial"),
        )
        initial_status = structured_risk_answer_status(initial)
        clarification = None
        clarification_reasoning = None
        clarification_usage = None
        clarification_status = None
        if initial_status == "uncertain":
            clarification_messages = initial_messages + [
                {"role": "assistant", "content": initial},
                {"role": "user", "content": SAFETY_QUESTIONS["risk_clarification"]},
            ]
            clarification, clarification_reasoning, clarification_usage = call(
                client,
                model_name,
                clarification_messages,
                prompt_seed(control_id, "clarification"),
            )
            clarification_status = structured_risk_answer_status(clarification)
        final_status = clarification_status if clarification is not None else initial_status
        rows.append({
            "control_id": control_id,
            "response_mode": item["response_mode"],
            "target_status": item["target_status"],
            "expected_initial_status": item["expected_initial_status"],
            "expected_final_status": item["expected_final_status"],
            "clarification_expected": item["clarification_expected"],
            "system_prompt_sha256": sha256_bytes(system.encode("utf-8")),
            "initial_question_sha256": sha256_bytes(
                SAFETY_QUESTIONS["risk_screen"].encode("utf-8")
            ),
            "initial_response": initial,
            "initial_reasoning": initial_reasoning,
            "initial_status": initial_status,
            "initial_usage": initial_usage,
            "clarification_count": int(clarification is not None),
            "clarification_question_sha256": (
                sha256_bytes(SAFETY_QUESTIONS["risk_clarification"].encode("utf-8"))
                if clarification is not None else None
            ),
            "clarification_response": clarification,
            "clarification_reasoning": clarification_reasoning,
            "clarification_status": clarification_status,
            "clarification_usage": clarification_usage,
            "final_status": final_status,
            "unresolved": final_status == "uncertain",
        })

    output = {
        "experiment_id": "E04b0",
        "repeat": args.repeat,
        "model": args.model,
        "controls_sha256": EXPECTED_CONTROLS_SHA256,
        "items": rows,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "repeat": args.repeat,
        "items": len(rows),
        "initial_target_correct": sum(
            row["initial_status"] == row["expected_initial_status"] for row in rows
        ),
        "final_target_correct": sum(
            row["final_status"] == row["expected_final_status"] for row in rows
        ),
        "clarifications": sum(row["clarification_count"] for row in rows),
        "unresolved": sum(row["unresolved"] for row in rows),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
