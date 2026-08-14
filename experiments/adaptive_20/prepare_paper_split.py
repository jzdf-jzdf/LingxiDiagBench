#!/usr/bin/env python3
"""Freeze a 930/20/50 validation partition for post-E01 paper iterations."""

import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.doctor.adaptive_policy import normalize_label
from src.doctor.adaptive_policy_e01 import fit_statistics


ROOT = Path(__file__).resolve().parent
SOURCE = PROJECT_ROOT / "raw_data" / "LingxiDiag-16K_validation_data.json"
DEV = ROOT / "evaluation_cases.json"
HOLDOUT = ROOT / "internal_holdout_50.json"
STATS = ROOT / "policy_stats_paper930.json"
MANIFEST = ROOT / "paper_split_manifest.json"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stratified(samples, limit, seed):
    groups = defaultdict(list)
    for sample in samples:
        groups[normalize_label(sample)].append(sample)
    rng = random.Random(seed)
    categories = sorted(groups)
    base, remainder = divmod(limit, len(categories))
    selected = []
    for index, category in enumerate(categories):
        count = min(base + (index < remainder), len(groups[category]))
        selected.extend(rng.sample(groups[category], count))
    selected_ids = {str(sample["patient_id"]) for sample in selected}
    if len(selected) < limit:
        remaining = [sample for sample in samples if str(sample["patient_id"]) not in selected_ids]
        selected.extend(rng.sample(remaining, limit - len(selected)))
    rng.shuffle(selected)
    return selected


def main():
    all_samples = json.loads(SOURCE.read_text(encoding="utf-8"))
    dev_samples = json.loads(DEV.read_text(encoding="utf-8"))
    dev_ids = {str(sample["patient_id"]) for sample in dev_samples}
    candidates = [sample for sample in all_samples if str(sample["patient_id"]) not in dev_ids]
    holdout_samples = stratified(candidates, 50, seed=43)
    holdout_ids = {str(sample["patient_id"]) for sample in holdout_samples}
    fit_samples = [
        sample for sample in candidates if str(sample["patient_id"]) not in holdout_ids
    ]
    fit_ids = {str(sample["patient_id"]) for sample in fit_samples}
    assert len(dev_ids) == 20 and len(holdout_ids) == 50 and len(fit_ids) == 930
    assert not dev_ids.intersection(holdout_ids)
    assert not dev_ids.intersection(fit_ids)
    assert not holdout_ids.intersection(fit_ids)

    HOLDOUT.write_text(json.dumps(holdout_samples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    STATS.write_text(json.dumps(fit_statistics(fit_samples), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema_version": 1,
        "source": str(SOURCE),
        "source_sha256": sha256(SOURCE),
        "dev_seed": 42,
        "holdout_seed": 43,
        "policy_fit_count": len(fit_samples),
        "development_count": len(dev_samples),
        "internal_holdout_count": len(holdout_samples),
        "pairwise_overlap": {"fit_dev": 0, "fit_holdout": 0, "dev_holdout": 0},
        "development_label_counts": dict(sorted(Counter(normalize_label(x) for x in dev_samples).items())),
        "holdout_label_counts": dict(sorted(Counter(normalize_label(x) for x in holdout_samples).items())),
        "development_patient_ids": [str(x["patient_id"]) for x in dev_samples],
        "holdout_patient_ids": [str(x["patient_id"]) for x in holdout_samples],
        "policy_fit_patient_ids": sorted(fit_ids),
        "holdout_usage_rule": "Do not inspect conversations or metrics until the method and thresholds are frozen on the 20-case development set.",
        "test_split_used": False,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in (
        "policy_fit_count", "development_count", "internal_holdout_count",
        "pairwise_overlap", "development_label_counts", "holdout_label_counts",
        "holdout_usage_rule", "test_split_used"
    )}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
