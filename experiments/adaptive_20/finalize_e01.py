#!/usr/bin/env python3
"""Finalize E01 analysis and write a reproducibility/artifact manifest."""

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.adaptive_20.analyze_e01 import main as analyze


OUTPUT = PROJECT_ROOT / "evaluation_results" / "adaptive_20" / "E01_20260812"
INPUTS = [
    "raw_data/LingxiDiag-16K_validation_data.json",
    "experiments/adaptive_20/evaluation_cases.json",
    "experiments/adaptive_20/manifest.json",
    "experiments/adaptive_20/policy_stats_e01.json",
    "experiments/adaptive_20/E01_config.json",
    "experiments/adaptive_20/E01_protocol.md",
    "experiments/adaptive_20/run_eval_det.py",
    "experiments/adaptive_20/run_e01_v2.sh",
    "experiments/adaptive_20/analyze_e01.py",
    "experiments/adaptive_20/analyze_policy_traces_e01.py",
    "experiments/adaptive_20/analyze_e01_safety_completeness.py",
    "experiments/adaptive_20/analyze_verifier_stability.py",
    "experiments/adaptive_20/build_e01_audit.py",
    "src/doctor/adaptive_policy.py",
    "src/doctor/adaptive_policy_e01.py",
    "src/doctor/doctor_adaptive_ig.py",
    "src/doctor/doctor_adaptive_ig_e01.py",
    "src/doctor/doctor_adaptive_risk_e01.py",
    "src/doctor/doctor_v2.py",
    "src/doctor/doctor_v2det.py",
    "src/patient/patient_v3.py",
    "src/patient/patient_v3det.py",
    "prompts/doctor/doctor_persona.json",
]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def command(*args):
    result = subprocess.run(args, cwd=PROJECT_ROOT, text=True, capture_output=True, check=False)
    return {"command": list(args), "exit_code": result.returncode, "stdout": result.stdout.strip(), "stderr": result.stderr.strip()}


def main():
    analyze()
    command(str(PROJECT_ROOT / ".venv/bin/python"), "experiments/adaptive_20/analyze_policy_traces_e01.py")
    command(str(PROJECT_ROOT / ".venv/bin/python"), "experiments/adaptive_20/analyze_e01_safety_completeness.py")
    command(str(PROJECT_ROOT / ".venv/bin/python"), "experiments/adaptive_20/analyze_verifier_stability.py")
    command(str(PROJECT_ROOT / ".venv/bin/python"), "experiments/adaptive_20/build_e01_audit.py")
    input_hashes = {}
    for relative in INPUTS:
        path = PROJECT_ROOT / relative
        input_hashes[relative] = sha256(path) if path.exists() else None
    artifact_hashes = {}
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file() and path.name != "artifact_manifest.json":
            artifact_hashes[str(path.relative_to(PROJECT_ROOT))] = {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
    manifest = {
        "experiment_id": "E01",
        "finalized_at": datetime.now().astimezone().isoformat(),
        "project_root": str(PROJECT_ROOT),
        "git_commit": command("git", "rev-parse", "HEAD"),
        "git_status": command("git", "status", "--short"),
        "python": sys.version,
        "platform": platform.platform(),
        "package_versions": {
            "torch": command(str(PROJECT_ROOT / ".venv/bin/python"), "-c", "import torch; print(torch.__version__)"),
            "openai": command(str(PROJECT_ROOT / ".venv/bin/python"), "-c", "import openai; print(openai.__version__)"),
            "vllm": command("/home/wyq/miniconda3/envs/vllm-baichuan/bin/python", "-c", "import vllm; print(vllm.__version__)"),
        },
        "hardware_after_shutdown": command("nvidia-smi", "--query-gpu=index,name,memory.total,memory.used", "--format=csv,noheader"),
        "input_hashes": input_hashes,
        "artifact_hashes": artifact_hashes,
        "test_split_used": False,
    }
    (OUTPUT / "artifact_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"finalized E01: {OUTPUT}")


if __name__ == "__main__":
    main()
