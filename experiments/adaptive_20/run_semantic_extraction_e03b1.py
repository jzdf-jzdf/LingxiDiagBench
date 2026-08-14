#!/usr/bin/env python3
"""Run one frozen E03b1 semantic-extraction pass."""

import argparse
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.doctor.semantic_topic_extractor_e03b1 import SemanticTopicExtractor
from src.llm import llm_tools_api


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs-file", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--repeat", type=int, required=True)
    args = parser.parse_args()

    items = json.loads(Path(args.inputs_file).read_text(encoding="utf-8"))
    if len(items) != 35 or len({item["item_id"] for item in items}) != 35:
        raise RuntimeError("unexpected frozen input shape")

    client = llm_tools_api.doctor_client_init(args.model)
    model_name = args.model.split("@")[0]
    extractor = SemanticTopicExtractor(client, model_name, seed=20260812 + 800000)
    results = []
    for index, item in enumerate(items, start=1):
        print(f"extract repeat={args.repeat} item={index}/{len(items)} id={item['item_id']}")
        extraction = extractor.extract(item["text"])
        results.append({
            "item_id": item["item_id"],
            "source": item["source"],
            "sample_id": item["sample_id"],
            "text_sha256": sha256_text(item["text"]),
            "expected": item["expected"],
            "extraction": extraction,
        })

    output = {
        "experiment_id": "E03b1",
        "repeat": args.repeat,
        "model": args.model,
        "items": results,
        "development_items": 20,
        "control_items": sum(item["source"] == "synthetic_control" for item in items),
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "repeat": args.repeat,
        "items": len(results),
        "parse_valid": sum(x["extraction"]["parse_valid"] for x in results),
        "raw_grounded": sum(x["extraction"]["raw_grounding_valid"] for x in results),
        "canonicalizations": sum(x["extraction"]["canonicalization_count"] for x in results),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
