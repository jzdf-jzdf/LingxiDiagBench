#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/wyq/LingxiDiagBench"
OUTPUT_ROOT="$PROJECT_ROOT/evaluation_results/adaptive_20/E02c_20260812"
VLLM_BIN="/home/wyq/miniconda3/envs/vllm-baichuan/bin/vllm"
MODEL_PATH="/home/wyq/models/Qwen3-8B"
MODEL_SPEC="Qwen3-8B@127.0.0.1:9060"
PYTHON="$PROJECT_ROOT/.venv/bin/python"
RUNNER="$PROJECT_ROOT/experiments/adaptive_20/run_eval_repro_greedy.py"
V2_DIALOGUES="$PROJECT_ROOT/evaluation_results/adaptive_20/E01_20260812/v2det/dialogues_v2det_Qwen3-8B_127.0.0.1_9060_evaluation_cases_20260812_162630.json"
IG_DIALOGUES="$PROJECT_ROOT/evaluation_results/adaptive_20/E01_20260812/adaptive_ig_e01/dialogues_adaptive_ig_e01_Qwen3-8B_127.0.0.1_9060_evaluation_cases_20260812_164908.json"

mkdir -p "$OUTPUT_ROOT"
cd "$PROJECT_ROOT"
export EXPERIMENT_SEED=20260812 CUDA_VISIBLE_DEVICES=0 VLLM_BATCH_INVARIANT=1
VLLM_PID=""
cleanup() {
  status=$?
  if [[ -n "$VLLM_PID" ]] && kill -0 "$VLLM_PID" 2>/dev/null; then
    kill -INT "$VLLM_PID" 2>/dev/null || true
    wait "$VLLM_PID" 2>/dev/null || true
  fi
  printf '%s E02c exit_status=%s; local model stopped\n' "$(date --iso-8601=seconds)" "$status"
  exit "$status"
}
trap cleanup EXIT INT TERM

printf '%s E02c start\n' "$(date --iso-8601=seconds)"
env VLLM_WORKER_MULTIPROC_METHOD=spawn "$VLLM_BIN" serve "$MODEL_PATH" \
  --served-model-name Qwen3-8B --host 127.0.0.1 --port 9060 \
  --dtype bfloat16 --max-model-len 20480 --gpu-memory-utilization 0.85 \
  --attention-backend FLASH_ATTN \
  --reasoning-parser qwen3 --generation-config vllm \
  >"$OUTPUT_ROOT/vllm.log" 2>&1 &
VLLM_PID=$!
for _ in $(seq 1 180); do
  curl -fsS http://127.0.0.1:9060/health >/dev/null && break
  sleep 1
done
curl -fsS http://127.0.0.1:9060/health >/dev/null
printf '%s model healthy; pid=%s\n' "$(date --iso-8601=seconds)" "$VLLM_PID"

for repeat in 1 2; do
  for strategy in v2det adaptive_ig_e01; do
    if [[ "$strategy" == "v2det" ]]; then dialogue_file="$V2_DIALOGUES"; else dialogue_file="$IG_DIALOGUES"; fi
    strategy_dir="$OUTPUT_ROOT/repeat_$repeat/$strategy"
    mkdir -p "$strategy_dir"
    printf '%s repeat=%s strategy=%s verification_start\n' "$(date --iso-8601=seconds)" "$repeat" "$strategy"
    "$PYTHON" "$RUNNER" --verify-only --dialogue-file "$dialogue_file" \
      --verifier-model "$MODEL_SPEC" --max-workers 1 --output-dir "$strategy_dir" \
      >"$strategy_dir/verification.log" 2>&1
    printf '%s repeat=%s strategy=%s verification_complete\n' "$(date --iso-8601=seconds)" "$repeat" "$strategy"
  done
done
EVALUATION_EXPERIMENT_ID=E02c EVALUATION_OUTPUT_NAME=E02c_20260812 \
  "$PYTHON" "$PROJECT_ROOT/experiments/adaptive_20/analyze_e02.py"
printf '%s E02c complete\n' "$(date --iso-8601=seconds)"
