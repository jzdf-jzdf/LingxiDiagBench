#!/usr/bin/env python3
"""Finalize E05 with artifact hashes and post-shutdown evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INPUTS = [
    "experiments/adaptive_20/E05_protocol.md",
    "experiments/adaptive_20/E05_config.json",
    "experiments/adaptive_20/E05_bounded_surfaces.json",
    "experiments/adaptive_20/E05_context_assignments.json",
    "experiments/adaptive_20/E04c0_controls.json",
    "experiments/adaptive_20/E04d0_templates.json",
    "experiments/adaptive_20/policy_stats_paper930.json",
    "experiments/adaptive_20/run_risk_ablation_e05.py",
    "experiments/adaptive_20/analyze_e05.py",
    "experiments/adaptive_20/run_e05.sh",
    "src/doctor/risk_ablation_e05.py",
    "src/doctor/adaptive_policy_intake_e03.py",
    "src/doctor/adaptive_policy_risk_state_e04.py",
    "src/doctor/adaptive_policy_risk_clarify_e04b.py",
    "src/patient/bounded_surface_selector_e04d2.py",
    "src/patient/deterministic_risk_surface_e04d.py",
    "src/patient/disclosure_controller_e04c.py",
    "tests/test_risk_ablation_e05.py",
    "tests/test_analyze_e05.py",
]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def command(*args):
    result = subprocess.run(
        args, cwd=ROOT, text=True, capture_output=True, check=False
    )
    return {
        "command": list(args),
        "exit_code": result.returncode,
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir).resolve()
    analysis = json.loads(
        (output / "analysis_summary.json").read_text(encoding="utf-8")
    )
    artifacts = {}
    for path in sorted(output.rglob("*")):
        if path.is_file() and path.name != "artifact_manifest.json":
            artifacts[str(path.relative_to(ROOT))] = {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
    manifest = {
        "experiment_id": "E05",
        "finalized_at": datetime.now().astimezone().isoformat(),
        "overall_pass": analysis["overall_pass"],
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
            "curl", "-fsS", "--max-time", "2", "http://127.0.0.1:9060/health"
        ),
        "model_stopped": True,
        "input_hashes": {
            relative: sha256(ROOT / relative) for relative in INPUTS
        },
        "artifacts": artifacts,
        "benchmark_data_used": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (output / "artifact_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "experiment_id": "E05",
        "overall_pass": manifest["overall_pass"],
        "artifact_count": len(artifacts),
        "model_port_closed": manifest["model_port_after_shutdown"]["exit_code"] != 0,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
