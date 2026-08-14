#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/wyq/LingxiDiagBench"
OUTPUT_ROOT="$PROJECT_ROOT/evaluation_results/adaptive_20/E03_20260812"
VLLM_BIN="/home/wyq/miniconda3/envs/vllm-baichuan/bin/vllm"
MODEL_PATH="/home/wyq/models/Qwen3-8B"
MODEL_SPEC="Qwen3-8B@127.0.0.1:9060"
PYTHON="$PROJECT_ROOT/.venv/bin/python"
RUNNER="$PROJECT_ROOT/experiments/adaptive_20/run_eval_repro_greedy.py"
ANALYZER="$PROJECT_ROOT/experiments/adaptive_20/analyze_e03.py"
DATA="$PROJECT_ROOT/experiments/adaptive_20/evaluation_cases.json"
POLICY_STATS="$PROJECT_ROOT/experiments/adaptive_20/policy_stats_paper930.json"
EXECUTION_LOG="$OUTPUT_ROOT/execution_log.md"

if [[ -e "$OUTPUT_ROOT/adaptive_ig_paper930_e03" || -e "$OUTPUT_ROOT/adaptive_ig_intake_e03" ]]; then
  echo "E03 output already exists; refusing to mix runs: $OUTPUT_ROOT" >&2
  exit 2
fi

mkdir -p "$OUTPUT_ROOT"
cd "$PROJECT_ROOT"
export EXPERIMENT_SEED=20260812
export PATIENT_AGENT_REASONING=false
export DOCTOR_AGENT_REASONING=false
export LLM_MAX_TOKENS=256
export ADAPTIVE_POLICY_STATS="$POLICY_STATS"
export CUDA_VISIBLE_DEVICES=0
export VLLM_BATCH_INVARIANT=1

VLLM_PID=""
log_event() {
  printf -- '- %s %s\n' "$(date --iso-8601=seconds)" "$*" | tee -a "$EXECUTION_LOG"
}
cleanup() {
  status=$?
  if [[ -n "$VLLM_PID" ]] && kill -0 "$VLLM_PID" 2>/dev/null; then
    kill -INT "$VLLM_PID" 2>/dev/null || true
    wait "$VLLM_PID" 2>/dev/null || true
  fi
  log_event "E03 exit_status=$status; local model stopped"
  exit "$status"
}
trap cleanup EXIT INT TERM

printf '# E03 execution log\n\n' >"$EXECUTION_LOG"
log_event "E03 start; development cases only; holdout/test sealed"
env VLLM_WORKER_MULTIPROC_METHOD=spawn "$VLLM_BIN" serve "$MODEL_PATH" \
  --served-model-name Qwen3-8B \
  --host 127.0.0.1 \
  --port 9060 \
  --dtype bfloat16 \
  --max-model-len 20480 \
  --gpu-memory-utilization 0.85 \
  --attention-backend FLASH_ATTN \
  --reasoning-parser qwen3 \
  --generation-config vllm \
  >"$OUTPUT_ROOT/vllm.log" 2>&1 &
VLLM_PID=$!

healthy=false
for _ in $(seq 1 180); do
  if curl -fsS http://127.0.0.1:9060/health >/dev/null; then
    healthy=true
    break
  fi
  if ! kill -0 "$VLLM_PID" 2>/dev/null; then
    wait "$VLLM_PID"
    exit $?
  fi
  sleep 1
done
if [[ "$healthy" != true ]]; then
  log_event "model health timeout"
  exit 1
fi
log_event "model healthy; pid=$VLLM_PID"

for strategy in adaptive_ig_paper930_e03 adaptive_ig_intake_e03; do
  strategy_dir="$OUTPUT_ROOT/$strategy"
  mkdir -p "$strategy_dir"
  log_event "strategy=$strategy generation_start"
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
  log_event "strategy=$strategy generation_complete dialogue=$dialogue_file"

  log_event "strategy=$strategy verification_start"
  "$PYTHON" "$RUNNER" \
    --verify-only \
    --dialogue-file "$dialogue_file" \
    --verifier-model "$MODEL_SPEC" \
    --max-workers 1 \
    --output-dir "$strategy_dir" \
    >"$strategy_dir/verification.log" 2>&1
  log_event "strategy=$strategy verification_complete"
done

"$PYTHON" "$ANALYZER"
log_event "E03 analysis_complete"
