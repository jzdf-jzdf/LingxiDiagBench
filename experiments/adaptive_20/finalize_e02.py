#!/usr/bin/env python3
"""Write hashes, environment and shutdown evidence for completed E02."""

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT_ID = os.getenv("EVALUATION_EXPERIMENT_ID", "E02")
OUTPUT_NAME = os.getenv("EVALUATION_OUTPUT_NAME", "E02_20260812")
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / OUTPUT_NAME
COMMON_INPUTS = (
    "experiments/adaptive_20/analyze_e02.py",
    "evaluation_results/adaptive_20/E01_20260812/v2det/dialogues_v2det_Qwen3-8B_127.0.0.1_9060_evaluation_cases_20260812_162630.json",
    "evaluation_results/adaptive_20/E01_20260812/adaptive_ig_e01/dialogues_adaptive_ig_e01_Qwen3-8B_127.0.0.1_9060_evaluation_cases_20260812_164908.json",
)
E02_INPUTS = (
    "experiments/adaptive_20/E02_protocol.md",
    "experiments/adaptive_20/E02_config.json",
    "experiments/adaptive_20/run_e02.sh",
    "experiments/adaptive_20/run_eval_repro.py",
    "tests/test_repro_adapter.py",
)
E02B_INPUTS = (
    "experiments/adaptive_20/E02b_protocol.md",
    "experiments/adaptive_20/E02b_config.json",
    "experiments/adaptive_20/run_e02b.sh",
    "experiments/adaptive_20/run_eval_repro.py",
    "experiments/adaptive_20/run_eval_repro_greedy.py",
    "tests/test_repro_adapter.py",
    "tests/test_repro_greedy_adapter.py",
)
E02C_INPUTS = (
    "experiments/adaptive_20/E02c_protocol.md",
    "experiments/adaptive_20/E02c_config.json",
    "experiments/adaptive_20/run_e02c.sh",
    "experiments/adaptive_20/run_eval_repro.py",
    "experiments/adaptive_20/run_eval_repro_greedy.py",
    "tests/test_repro_adapter.py",
    "tests/test_repro_greedy_adapter.py",
)
VARIANT_INPUTS = {"E02": E02_INPUTS, "E02b": E02B_INPUTS, "E02c": E02C_INPUTS}
INPUTS = COMMON_INPUTS + VARIANT_INPUTS[EXPERIMENT_ID]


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
    analysis_path = OUTPUT / "analysis_summary.json"
    if not analysis_path.exists():
        raise FileNotFoundError("E02 analysis is not complete")
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    artifacts = {}
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file() and path.name != "artifact_manifest.json":
            artifacts[str(path.relative_to(ROOT))] = {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
    manifest = {
        "experiment_id": EXPERIMENT_ID,
        "finalized_at": datetime.now().astimezone().isoformat(),
        "overall_pass": analysis["overall_pass"],
        "git_commit": command("git", "rev-parse", "HEAD"),
        "git_status": command("git", "status", "--short"),
        "python": sys.version,
        "platform": platform.platform(),
        "package_versions": {
            "openai": command(str(ROOT / ".venv/bin/python"), "-c", "import openai; print(openai.__version__)"),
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
        "input_hashes": {relative: sha256(ROOT / relative) for relative in INPUTS},
        "artifact_hashes": artifacts,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "artifact_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "overall_pass": manifest["overall_pass"],
        "artifact_files": len(artifacts),
        "hardware_after_shutdown": manifest["hardware_after_shutdown"]["stdout"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
