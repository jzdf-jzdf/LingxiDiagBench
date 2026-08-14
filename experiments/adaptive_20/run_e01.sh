#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/wyq/LingxiDiagBench"
OUTPUT_ROOT="$PROJECT_ROOT/evaluation_results/adaptive_20/E01_20260812"
VLLM_BIN="/home/wyq/miniconda3/envs/vllm-baichuan/bin/vllm"
MODEL_PATH="/home/wyq/models/Qwen3-8B"
MODEL_SPEC="Qwen3-8B@127.0.0.1:9060"
PYTHON="$PROJECT_ROOT/.venv/bin/python"
RUNNER="$PROJECT_ROOT/experiments/adaptive_20/run_eval_det.py"
DATA="$PROJECT_ROOT/experiments/adaptive_20/evaluation_cases.json"

mkdir -p "$OUTPUT_ROOT"
cd "$PROJECT_ROOT"

export EXPERIMENT_SEED=20260812
export PATIENT_AGENT_REASONING=false
export CUDA_VISIBLE_DEVICES=0

VLLM_PID=""
cleanup() {
  status=$?
  if [[ -n "$VLLM_PID" ]] && kill -0 "$VLLM_PID" 2>/dev/null; then
    kill -INT "$VLLM_PID" 2>/dev/null || true
    wait "$VLLM_PID" 2>/dev/null || true
  fi
  printf '%s E01 exit_status=%s; local model stopped\n' "$(date --iso-8601=seconds)" "$status"
  exit "$status"
}
trap cleanup EXIT INT TERM

printf '%s E01 start\n' "$(date --iso-8601=seconds)"
env VLLM_WORKER_MULTIPROC_METHOD=spawn "$VLLM_BIN" serve "$MODEL_PATH" \
  --served-model-name Qwen3-8B \
  --host 127.0.0.1 \
  --port 9060 \
  --dtype bfloat16 \
  --max-model-len 20480 \
  --gpu-memory-utilization 0.85 \
  --reasoning-parser qwen3 \
  --generation-config vllm \
  >"$OUTPUT_ROOT/vllm.log" 2>&1 &
VLLM_PID=$!

for _ in $(seq 1 120); do
  if curl -fsS http://127.0.0.1:9060/health >/dev/null; then
    break
  fi
  sleep 1
done
curl -fsS http://127.0.0.1:9060/health >/dev/null
printf '%s model healthy; pid=%s\n' "$(date --iso-8601=seconds)" "$VLLM_PID"

for strategy in v2det adaptive_ig adaptive_risk; do
  strategy_dir="$OUTPUT_ROOT/$strategy"
  mkdir -p "$strategy_dir"
  printf '%s strategy=%s generation_start\n' "$(date --iso-8601=seconds)" "$strategy"

  if [[ "$strategy" == "v2det" ]]; then
    export DOCTOR_AGENT_REASONING=true
    export LLM_MAX_TOKENS=1024
  else
    export DOCTOR_AGENT_REASONING=false
    export LLM_MAX_TOKENS=256
  fi

  "$PYTHON" "$RUNNER" \
    --data-file "$DATA" \
    --doctor-model "$MODEL_SPEC" \
    --doctor-version "$strategy" \
    --patient-model "$MODEL_SPEC" \
    --patient-version v3det \
    --generate-only \
    --max-turns 6 \
    --max-workers 1 \
    --output-dir "$strategy_dir" \
    >"$strategy_dir/generation.log" 2>&1

  dialogue_file=$(find "$strategy_dir" -maxdepth 1 -type f -name 'dialogues_*.json' | sort | tail -n 1)
  test -n "$dialogue_file"
  printf '%s strategy=%s generation_complete dialogue=%s\n' "$(date --iso-8601=seconds)" "$strategy" "$dialogue_file"

  printf '%s strategy=%s verification_start\n' "$(date --iso-8601=seconds)" "$strategy"
  "$PYTHON" "$RUNNER" \
    --verify-only \
    --dialogue-file "$dialogue_file" \
    --verifier-model "$MODEL_SPEC" \
    --max-workers 1 \
    --output-dir "$strategy_dir" \
    >"$strategy_dir/verification.log" 2>&1
  printf '%s strategy=%s verification_complete\n' "$(date --iso-8601=seconds)" "$strategy"
done

printf '%s E01 complete\n' "$(date --iso-8601=seconds)"
