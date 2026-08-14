#!/usr/bin/env python3
"""Finalize E04 with input, historical-control, and output hashes."""

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E04_20260814"
INPUTS = [
    "experiments/adaptive_20/evaluation_cases.json",
    "experiments/adaptive_20/policy_stats_paper930.json",
    "experiments/adaptive_20/E04_protocol.md",
    "experiments/adaptive_20/E04_config.json",
    "experiments/adaptive_20/run_e04.sh",
    "experiments/adaptive_20/run_eval_repro.py",
    "experiments/adaptive_20/run_eval_repro_greedy.py",
    "experiments/adaptive_20/analyze_e04.py",
    "experiments/adaptive_20/posthoc_error_analysis_e04.py",
    "src/doctor/adaptive_policy_risk_state_e04.py",
    "src/doctor/doctor_adaptive_risk_deadline_e04.py",
    "src/doctor/doctor_adaptive_risk_state_e04.py",
    "src/patient/patient_v3det.py",
    "tests/test_adaptive_policy_risk_state_e04.py",
    "tests/test_analyze_e04.py",
    "evaluation_results/adaptive_20/E03_20260812/adaptive_ig_intake_e03/dialogues_adaptive_ig_intake_e03_Qwen3-8B_127.0.0.1_9060_evaluation_cases_20260812_192937.json",
    "evaluation_results/adaptive_20/E03_20260812/adaptive_ig_intake_e03/diagnosis_details_2class_Qwen3-8B_127.0.0.1_9060_20260812_193216.json",
    "evaluation_results/adaptive_20/E03_20260812/adaptive_ig_intake_e03/diagnosis_details_4class_Qwen3-8B_127.0.0.1_9060_20260812_193216.json",
    "evaluation_results/adaptive_20/E03_20260812/adaptive_ig_intake_e03/diagnosis_details_12class_Qwen3-8B_127.0.0.1_9060_20260812_193216.json",
]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def command(*args):
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=False)
    return {"command": list(args), "exit_code": result.returncode, "stdout": result.stdout.strip(), "stderr": result.stderr.strip()}


def main():
    analysis = json.loads((OUTPUT / "analysis_summary.json").read_text(encoding="utf-8"))
    input_hashes = {relative: sha256(ROOT / relative) for relative in INPUTS}
    artifacts = {}
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file() and path.name != "artifact_manifest.json":
            artifacts[str(path.relative_to(ROOT))] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    manifest = {
        "experiment_id": "E04",
        "finalized_at": datetime.now().astimezone().isoformat(),
        "overall_process_support": analysis["overall_process_support"],
        "git_commit": command("git", "rev-parse", "HEAD"),
        "git_status": command("git", "status", "--short"),
        "python": sys.version,
        "platform": platform.platform(),
        "package_versions": {
            "openai": command(str(ROOT / ".venv/bin/python"), "-c", "import openai; print(openai.__version__)"),
            "vllm": command("/home/wyq/miniconda3/envs/vllm-baichuan/bin/python", "-c", "import vllm; print(vllm.__version__)"),
        },
        "hardware_after_shutdown": command("nvidia-smi", "--query-gpu=index,name,memory.total,memory.used", "--format=csv,noheader"),
        "model_port_after_shutdown": command("curl", "-fsS", "--max-time", "2", "http://127.0.0.1:9060/health"),
        "input_hashes": input_hashes,
        "artifact_hashes": artifacts,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "artifact_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "overall_process_support": manifest["overall_process_support"],
        "artifact_files": len(artifacts),
        "model_port_closed": manifest["model_port_after_shutdown"]["exit_code"] != 0,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
