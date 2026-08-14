#!/usr/bin/env python3
"""Finalize E03 analysis and write a reproducibility/artifact manifest."""

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E03_20260812"
INPUTS = [
    "experiments/adaptive_20/evaluation_cases.json",
    "experiments/adaptive_20/paper_split_manifest.json",
    "experiments/adaptive_20/policy_stats_paper930.json",
    "experiments/adaptive_20/E03_protocol.md",
    "experiments/adaptive_20/E03_config.json",
    "experiments/adaptive_20/run_e03.sh",
    "experiments/adaptive_20/run_eval_repro.py",
    "experiments/adaptive_20/run_eval_repro_greedy.py",
    "experiments/adaptive_20/analyze_e03.py",
    "experiments/adaptive_20/analyze_e03_failure.py",
    "src/doctor/adaptive_policy.py",
    "src/doctor/adaptive_policy_e01.py",
    "src/doctor/adaptive_policy_intake_e03.py",
    "src/doctor/doctor_adaptive_ig.py",
    "src/doctor/doctor_adaptive_ig_paper930_e03.py",
    "src/doctor/doctor_adaptive_ig_intake_e03.py",
    "src/patient/patient_v3det.py",
    "tests/test_adaptive_policy_intake_e03.py",
    "tests/test_analyze_e03.py",
]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def command(*args):
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=False)
    return {
        "command": list(args),
        "exit_code": result.returncode,
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
    }


def main():
    analysis = command(
        str(ROOT / ".venv/bin/python"),
        "experiments/adaptive_20/analyze_e03.py",
    )
    if analysis["exit_code"] != 0:
        raise RuntimeError(f"E03 analysis failed: {analysis['stderr']}")
    analysis_payload = json.loads((OUTPUT / "analysis_summary.json").read_text(encoding="utf-8"))
    input_hashes = {}
    for relative in INPUTS:
        path = ROOT / relative
        input_hashes[relative] = sha256(path) if path.exists() else None
    artifact_hashes = {}
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file() and path.name != "artifact_manifest.json":
            artifact_hashes[str(path.relative_to(ROOT))] = {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
    manifest = {
        "experiment_id": "E03",
        "finalized_at": datetime.now().astimezone().isoformat(),
        "process_support": analysis_payload["primary_process_endpoint"]["process_support"],
        "git_commit": command("git", "rev-parse", "HEAD"),
        "git_status": command("git", "status", "--short"),
        "python": sys.version,
        "platform": platform.platform(),
        "package_versions": {
            "openai": command(
                str(ROOT / ".venv/bin/python"),
                "-c",
                "import openai; print(openai.__version__)",
            ),
            "vllm": command(
                "/home/wyq/miniconda3/envs/vllm-baichuan/bin/python",
                "-c",
                "import vllm; print(vllm.__version__)",
            ),
        },
        "hardware_after_shutdown": command(
            "nvidia-smi",
            "--query-gpu=index,name,memory.total,memory.used",
            "--format=csv,noheader",
        ),
        "model_port_after_shutdown": command(
            "curl",
            "-fsS",
            "--max-time",
            "2",
            "http://127.0.0.1:9060/health",
        ),
        "input_hashes": input_hashes,
        "artifact_hashes": artifact_hashes,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "artifact_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "process_support": manifest["process_support"],
        "artifact_files": len(artifact_hashes),
        "gpu": manifest["hardware_after_shutdown"]["stdout"],
        "model_port_closed": manifest["model_port_after_shutdown"]["exit_code"] != 0,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
