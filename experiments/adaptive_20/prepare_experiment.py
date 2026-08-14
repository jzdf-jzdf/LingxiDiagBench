#!/usr/bin/env python3
"""Freeze the 20 evaluation cases and fit policy statistics on the other 980."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.doctor.adaptive_policy import fit_statistics, normalize_label


def stratified_sample(samples, limit=20, seed=42):
    groups = defaultdict(list)
    for sample in samples:
        groups[normalize_label(sample)].append(sample)
    rng = random.Random(seed)
    selected = []
    categories = sorted(groups)
    base, remainder = divmod(limit, len(categories))
    for index, category in enumerate(categories):
        count = min(base + (index < remainder), len(groups[category]))
        selected.extend(rng.sample(groups[category], count))
    if len(selected) < limit:
        selected_ids = {id(sample) for sample in selected}
        remaining = [sample for sample in samples if id(sample) not in selected_ids]
        selected.extend(rng.sample(remaining, min(limit - len(selected), len(remaining))))
    rng.shuffle(selected)
    return selected


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="raw_data/LingxiDiag-16K_validation_data.json")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    data_path = (PROJECT_ROOT / args.data).resolve()
    output_dir = Path(__file__).resolve().parent
    samples = json.loads(data_path.read_text(encoding="utf-8"))
    evaluation = stratified_sample(samples, args.limit, args.seed)
    evaluation_ids = {str(sample["patient_id"]) for sample in evaluation}
    fitting = [sample for sample in samples if str(sample["patient_id"]) not in evaluation_ids]

    eval_path = output_dir / "evaluation_cases.json"
    stats_path = output_dir / "policy_stats.json"
    manifest_path = output_dir / "manifest.json"
    eval_path.write_text(json.dumps(evaluation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stats_path.write_text(json.dumps(fit_statistics(fitting), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "source_data": str(data_path),
        "source_sha256": sha256(data_path),
        "seed": args.seed,
        "evaluation_samples": len(evaluation),
        "fitting_samples": len(fitting),
        "overlap": len(evaluation_ids.intersection(str(x["patient_id"]) for x in fitting)),
        "evaluation_label_counts": dict(sorted(Counter(normalize_label(x) for x in evaluation).items())),
        "evaluation_patient_ids": [str(x["patient_id"]) for x in evaluation],
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
