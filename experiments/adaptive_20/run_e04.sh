#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/wyq/LingxiDiagBench"
OUTPUT_ROOT="$PROJECT_ROOT/evaluation_results/adaptive_20/E04_20260814"
VLLM_BIN="/home/wyq/miniconda3/envs/vllm-baichuan/bin/vllm"
MODEL_PATH="/home/wyq/models/Qwen3-8B"
MODEL_SPEC="Qwen3-8B@127.0.0.1:9060"
PYTHON="$PROJECT_ROOT/.venv/bin/python"
RUNNER="$PROJECT_ROOT/experiments/adaptive_20/run_eval_repro_greedy.py"
ANALYZER="$PROJECT_ROOT/experiments/adaptive_20/analyze_e04.py"
DATA="$PROJECT_ROOT/experiments/adaptive_20/evaluation_cases.json"
POLICY_STATS="$PROJECT_ROOT/experiments/adaptive_20/policy_stats_paper930.json"
E03_DIR="$PROJECT_ROOT/evaluation_results/adaptive_20/E03_20260812/adaptive_ig_intake_e03"
EXECUTION_LOG="$OUTPUT_ROOT/execution_log.md"

if [[ -e "$OUTPUT_ROOT/adaptive_risk_deadline_e04" || -e "$OUTPUT_ROOT/adaptive_risk_state_e04" ]]; then
  echo "E04 output already exists; refusing to mix runs: $OUTPUT_ROOT" >&2
  exit 2
fi

test "$(sha256sum "$DATA" | cut -d' ' -f1)" = "0cf42475e606b8d59fe6c76769207af36f91529b6c5849b97cd23d15075e193e"
test "$(sha256sum "$POLICY_STATS" | cut -d' ' -f1)" = "6d3839baf2aef45e013c6dfa990115962d729e1374e5ed12ae0bfffa3444213b"
test "$(sha256sum "$E03_DIR/dialogues_adaptive_ig_intake_e03_Qwen3-8B_127.0.0.1_9060_evaluation_cases_20260812_192937.json" | cut -d' ' -f1)" = "c77682879a417bea21b15a65f65c321c576cd41c7c0fb7bf198f05e17373531e"
test "$(sha256sum "$E03_DIR/diagnosis_details_2class_Qwen3-8B_127.0.0.1_9060_20260812_193216.json" | cut -d' ' -f1)" = "208870ce4ec0c76eb3da03f72e7d4beeb0fb28512a1bfb23938719739a0acf2d"
test "$(sha256sum "$E03_DIR/diagnosis_details_4class_Qwen3-8B_127.0.0.1_9060_20260812_193216.json" | cut -d' ' -f1)" = "e5d606fb952356dc49259352cdef58893c66b7acd4ad469e4e05a79687d273cf"
test "$(sha256sum "$E03_DIR/diagnosis_details_12class_Qwen3-8B_127.0.0.1_9060_20260812_193216.json" | cut -d' ' -f1)" = "81de04e17cda27fa78782e5ec67d360ee24705c748b063f1e23277ee9983aa7d"

mkdir -p "$OUTPUT_ROOT"
cd "$PROJECT_ROOT"
export EXPERIMENT_SEED=20260812
export PATIENT_AGENT_REASONING=false
export DOCTOR_AGENT_REASONING=false
export LLM_MAX_TOKENS=256
export ADAPTIVE_POLICY_STATS="$POLICY_STATS"
export RISK_SCREEN_DEADLINE=3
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
  log_event "E04 exit_status=$status; local model stopped"
  exit "$status"
}
trap cleanup EXIT INT TERM

printf '# E04 execution log\n\n' >"$EXECUTION_LOG"
log_event "E04 start; historical E03 hashes verified; development only; holdout/test sealed"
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

for strategy in adaptive_risk_deadline_e04 adaptive_risk_state_e04; do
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
log_event "E04 analysis_complete"
