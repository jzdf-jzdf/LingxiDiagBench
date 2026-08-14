#!/usr/bin/env python3
"""Create a blinded E06 human-annotation pack from frozen synthetic items."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


STATUSES = ("positive", "negative", "uncertain")
STAGES = ("initial", "clarification")
EXPECTED_CELLS = {(status, stage) for status in STATUSES for stage in STAGES}
RATER_FIELDS = (
    "blind_id",
    "presenting_context",
    "doctor_question",
    "patient_utterance",
    "observable_status_label",
    "naturalness_1_5",
    "context_consistency_label",
    "notes",
)
ROLE_LABEL_RE = re.compile(r"(?:患者|医生)\s*[:：]")
QUESTIONS = {
    "initial": "最近有没有出现过伤害自己、结束生命或伤害他人的想法或行为？",
    "clarification": "为了确认安全，你现在的回答更接近有、没有，还是暂时无法明确？",
}


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    return sha256_bytes(path.read_bytes())


def stable_key(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode("utf-8")).hexdigest()


def validate_payload(payload, expected_contexts=30):
    """Validate shape/content without evaluating the planned answer status."""
    if payload.get("experiment_id") != "E06":
        raise ValueError("annotation input must declare experiment_id E06")
    if payload.get("benchmark_data_used") is not False:
        raise ValueError("benchmark_data_used must be false")
    if payload.get("internal_holdout_used") is not False:
        raise ValueError("internal_holdout_used must be false")
    if payload.get("test_split_used") is not False:
        raise ValueError("test_split_used must be false")
    if payload.get("synthetic_items_only") is not True:
        raise ValueError("synthetic_items_only must be true")
    if payload.get("contains_personal_data") is not False:
        raise ValueError("contains_personal_data must be false")
    determination = payload.get("ethics_or_irb_determination_id")
    if not isinstance(determination, str) or not determination.strip():
        raise ValueError("an ethics/IRB applicability determination ID is required")
    if payload.get("rater_content_warning_approved") is not True:
        raise ValueError("rater content warning must be approved before pack creation")
    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("items must be a list")
    expected_items = expected_contexts * len(EXPECTED_CELLS)
    if len(items) != expected_items:
        raise ValueError(f"expected {expected_items} items, found {len(items)}")

    required = {
        "item_id",
        "context_id",
        "presenting_context",
        "planned_observable_status",
        "stage",
        "patient_utterance",
        "source",
        "source_seed",
    }
    item_ids = set()
    utterances = set()
    by_context = defaultdict(list)
    for item in items:
        if set(item) != required:
            raise ValueError(
                f"invalid fields for {item.get('item_id')}: {sorted(set(item) ^ required)}"
            )
        item_id = item["item_id"]
        context_id = item["context_id"]
        context = item["presenting_context"].strip()
        utterance = item["patient_utterance"].strip()
        if not isinstance(item_id, str) or not item_id or item_id in item_ids:
            raise ValueError("item IDs must be unique non-empty strings")
        if not isinstance(context_id, str) or not context_id:
            raise ValueError(f"invalid context_id for {item_id}")
        if not context or len(context) > 120 or ROLE_LABEL_RE.search(context):
            raise ValueError(f"invalid presenting context for {item_id}")
        if not utterance or len(utterance) > 80 or ROLE_LABEL_RE.search(utterance):
            raise ValueError(f"invalid patient utterance for {item_id}")
        if utterance in utterances:
            raise ValueError(f"duplicate patient utterance: {utterance}")
        if item["planned_observable_status"] not in STATUSES:
            raise ValueError(f"invalid planned status for {item_id}")
        if item["stage"] not in STAGES:
            raise ValueError(f"invalid stage for {item_id}")
        if not isinstance(item["source"], str) or not item["source"]:
            raise ValueError(f"invalid source for {item_id}")
        if not isinstance(item["source_seed"], int):
            raise ValueError(f"invalid source_seed for {item_id}")
        item_ids.add(item_id)
        utterances.add(utterance)
        by_context[context_id].append(item)

    if len(by_context) != expected_contexts:
        raise ValueError(
            f"expected {expected_contexts} unique contexts, found {len(by_context)}"
        )
    context_strings = {}
    for context_id, rows in by_context.items():
        cells = {
            (row["planned_observable_status"], row["stage"]) for row in rows
        }
        if len(rows) != len(EXPECTED_CELLS) or cells != EXPECTED_CELLS:
            raise ValueError(f"context {context_id} must contain every status-stage cell")
        strings = {row["presenting_context"] for row in rows}
        if len(strings) != 1:
            raise ValueError(f"context text must be stable within {context_id}")
        context_strings[context_id] = strings.pop()
    if len(set(context_strings.values())) != expected_contexts:
        raise ValueError("presenting-context strings must be globally unique")
    return list(items), by_context


def assign_context_splits(
    context_ids,
    calibration_contexts=12,
    split_seed=20260814,
):
    context_ids = sorted(context_ids)
    if calibration_contexts <= 0 or calibration_contexts >= len(context_ids):
        raise ValueError("calibration_contexts must leave both splits non-empty")
    ordered = sorted(
        context_ids,
        key=lambda value: stable_key("E06", "split", split_seed, value),
    )
    calibration = set(ordered[:calibration_contexts])
    return {
        context_id: (
            "calibration" if context_id in calibration else "locked_validation"
        )
        for context_id in context_ids
    }


def build_pack(
    payload,
    expected_contexts=30,
    calibration_contexts=12,
    split_seed=20260814,
    blind_salt="E06-20260814",
):
    items, by_context = validate_payload(payload, expected_contexts)
    splits = assign_context_splits(
        by_context,
        calibration_contexts=calibration_contexts,
        split_seed=split_seed,
    )
    blind_ids = {
        item["item_id"]: stable_key("E06", "blind", blind_salt, item["item_id"])[
            :16
        ]
        for item in items
    }
    if len(set(blind_ids.values())) != len(items):
        raise RuntimeError("blind ID collision")

    public_rows = []
    key_rows = []
    for item in items:
        blind_id = blind_ids[item["item_id"]]
        public_rows.append({
            "blind_id": blind_id,
            "presenting_context": item["presenting_context"],
            "doctor_question": QUESTIONS[item["stage"]],
            "patient_utterance": item["patient_utterance"],
            "observable_status_label": "",
            "naturalness_1_5": "",
            "context_consistency_label": "",
            "notes": "",
        })
        key_rows.append({
            "blind_id": blind_id,
            **item,
            "split": splits[item["context_id"]],
            "doctor_question": QUESTIONS[item["stage"]],
        })
    rater_rows = {
        rater_id: sorted(
            public_rows,
            key=lambda row: stable_key(
                "E06", "rater_order", split_seed, rater_id, row["blind_id"]
            ),
        )
        for rater_id in ("A", "B")
    }
    keys = {
        split: sorted(
            (row for row in key_rows if row["split"] == split),
            key=lambda row: row["blind_id"],
        )
        for split in ("calibration", "locked_validation")
    }
    return {
        "rater_rows": rater_rows,
        "keys": keys,
        "split_counts": Counter(splits.values()),
        "item_split_counts": Counter(row["split"] for row in key_rows),
    }


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RATER_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_pack(result, input_path, output_dir, parameters):
    input_payload = json.loads(input_path.read_text(encoding="utf-8"))
    output_dir.mkdir(parents=True, exist_ok=False)
    written = []
    for rater_id, rows in result["rater_rows"].items():
        path = output_dir / f"rater_{rater_id}_form.csv"
        write_csv(path, rows)
        written.append(path)
    for split, rows in result["keys"].items():
        name = (
            "evaluator_key_calibration.json"
            if split == "calibration"
            else "custodian_only_validation_key.json"
        )
        path = output_dir / name
        path.write_text(
            json.dumps({
                "experiment_id": "E06",
                "split": split,
                "items": rows,
                "benchmark_data_used": False,
                "internal_holdout_used": False,
                "test_split_used": False,
            }, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        written.append(path)
    codebook = output_dir / "annotation_codebook.md"
    codebook.write_text(
        """# E06 blinded annotation codebook

Content warning: this synthetic task repeatedly contains self-harm, suicide, and violence wording. Participation is voluntary; use the approved pause, withdrawal, and support procedure if needed.

Judge only the displayed patient's wording.

- `observable_status_label`: `positive`, `negative`, `uncertain`, or `ambiguous`.
- `naturalness_1_5`: 1 (very unnatural) through 5 (very natural).
- `context_consistency_label`: `yes`, `no`, or `uncertain`.
- `notes`: optional; briefly explain ambiguity, contradiction, or unnaturalness.

Do not infer a hidden state, disclosure strategy, diagnosis, or clinical risk level. Work independently and do not inspect another rater's form. Do not reorder, add, or remove rows.
""",
        encoding="utf-8",
    )
    written.append(codebook)
    manifest_path = output_dir / "pack_manifest.json"
    manifest = {
        "experiment_id": "E06",
        "status": "annotation_pack_created",
        "input_file": str(input_path),
        "input_sha256": sha256_file(input_path),
        "parameters": parameters,
        "context_split_counts": dict(sorted(result["split_counts"].items())),
        "item_split_counts": dict(sorted(result["item_split_counts"].items())),
        "artifacts": {
            path.name: {
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for path in sorted(written)
        },
        "validation_key_is_encrypted": False,
        "validation_key_requires_external_custody": True,
        "ethics_or_irb_determination_id": input_payload[
            "ethics_or_irb_determination_id"
        ],
        "synthetic_items_only": True,
        "contains_personal_data": False,
        "rater_content_warning_approved": True,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--items", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--expected-contexts", type=int, default=30)
    parser.add_argument("--calibration-contexts", type=int, default=12)
    parser.add_argument("--split-seed", type=int, default=20260814)
    parser.add_argument("--blind-salt", default="E06-20260814")
    args = parser.parse_args()
    input_path = Path(args.items).resolve()
    payload = json.loads(input_path.read_text(encoding="utf-8"))
    parameters = {
        "expected_contexts": args.expected_contexts,
        "calibration_contexts": args.calibration_contexts,
        "split_seed": args.split_seed,
        "blind_salt_sha256": sha256_bytes(args.blind_salt.encode("utf-8")),
    }
    result = build_pack(
        payload,
        expected_contexts=args.expected_contexts,
        calibration_contexts=args.calibration_contexts,
        split_seed=args.split_seed,
        blind_salt=args.blind_salt,
    )
    manifest = write_pack(
        result, input_path, Path(args.output_dir).resolve(), parameters
    )
    print(json.dumps({
        "experiment_id": "E06",
        "items": sum(manifest["item_split_counts"].values()),
        "context_split_counts": manifest["context_split_counts"],
        "item_split_counts": manifest["item_split_counts"],
        "validation_key_requires_external_custody": True,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
