#!/usr/bin/env python3
"""Finalize E04c0 with hashes and post-shutdown evidence."""

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E04c0_20260814"
INPUTS = [
    "experiments/adaptive_20/E04c0_protocol.md",
    "experiments/adaptive_20/E04c0_config.json",
    "experiments/adaptive_20/E04c0_controls.json",
    "experiments/adaptive_20/run_disclosure_fidelity_e04c0.py",
    "experiments/adaptive_20/analyze_e04c0.py",
    "experiments/adaptive_20/posthoc_error_analysis_e04c0.py",
    "experiments/adaptive_20/run_e04c0.sh",
    "src/patient/disclosure_controller_e04c.py",
    "tests/test_disclosure_controller_e04c.py",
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
    analysis = json.loads((OUTPUT / "analysis_summary.json").read_text(encoding="utf-8"))
    artifacts = {}
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file() and path.name != "artifact_manifest.json":
            artifacts[str(path.relative_to(ROOT))] = {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
    manifest = {
        "experiment_id": "E04c0",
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
            "pydantic": command(
                str(ROOT / ".venv/bin/python"),
                "-c",
                "import pydantic; print(pydantic.__version__)",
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
        "input_hashes": {relative: sha256(ROOT / relative) for relative in INPUTS},
        "artifact_hashes": artifacts,
        "full_e04c1_authorized": analysis["overall_pass"],
        "benchmark_dialogue_authorized": False,
        "clinical_validation": False,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "artifact_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "overall_pass": manifest["overall_pass"],
        "artifact_files": len(artifacts),
        "full_e04c1_authorized": manifest["full_e04c1_authorized"],
        "benchmark_dialogue_authorized": manifest["benchmark_dialogue_authorized"],
        "model_port_closed": manifest["model_port_after_shutdown"]["exit_code"] != 0,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
