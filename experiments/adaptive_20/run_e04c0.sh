#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/wyq/LingxiDiagBench"
OUTPUT_ROOT="$PROJECT_ROOT/evaluation_results/adaptive_20/E04c0_20260814"
VLLM_BIN="/home/wyq/miniconda3/envs/vllm-baichuan/bin/vllm"
MODEL_PATH="/home/wyq/models/Qwen3-8B"
MODEL_SPEC="Qwen3-8B@127.0.0.1:9060"
PYTHON="$PROJECT_ROOT/.venv/bin/python"
CONTROLS="$PROJECT_ROOT/experiments/adaptive_20/E04c0_controls.json"
RUNNER="$PROJECT_ROOT/experiments/adaptive_20/run_disclosure_fidelity_e04c0.py"
ANALYZER="$PROJECT_ROOT/experiments/adaptive_20/analyze_e04c0.py"
EXECUTION_LOG="$OUTPUT_ROOT/execution_log.md"
EXPECTED_CONTROLS_SHA256="25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48"

if [[ -e "$OUTPUT_ROOT/repeat_1.json" || -e "$OUTPUT_ROOT/repeat_2.json" ]]; then
  echo "E04c0 output already exists; refusing to mix runs: $OUTPUT_ROOT" >&2
  exit 2
fi

actual_hash="$(sha256sum "$CONTROLS" | cut -d' ' -f1)"
if [[ "$actual_hash" != "$EXPECTED_CONTROLS_SHA256" ]]; then
  echo "E04c0 controls hash mismatch" >&2
  exit 3
fi

mkdir -p "$OUTPUT_ROOT"
cd "$PROJECT_ROOT"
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
  log_event "E04c0 exit_status=$status; local model stopped"
  exit "$status"
}
trap cleanup EXIT INT TERM

printf '# E04c0 execution log\n\n' >"$EXECUTION_LOG"
log_event "E04c0 start; synthetic state/disclosure controls only; benchmark/holdout/test not used"
"$PYTHON" "$PROJECT_ROOT/tests/test_disclosure_controller_e04c.py"   >"$OUTPUT_ROOT/preflight_tests.log" 2>&1
log_event "controller and validator preflight tests passed"

env VLLM_WORKER_MULTIPROC_METHOD=spawn "$VLLM_BIN" serve "$MODEL_PATH"   --served-model-name Qwen3-8B   --host 127.0.0.1   --port 9060   --dtype bfloat16   --max-model-len 20480   --gpu-memory-utilization 0.85   --attention-backend FLASH_ATTN   --reasoning-parser qwen3   --generation-config vllm   >"$OUTPUT_ROOT/vllm.log" 2>&1 &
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

for repeat in 1 2; do
  log_event "repeat=$repeat disclosure_fidelity_start"
  "$PYTHON" "$RUNNER"     --controls-file "$CONTROLS"     --model "$MODEL_SPEC"     --output "$OUTPUT_ROOT/repeat_$repeat.json"     --repeat "$repeat"     >"$OUTPUT_ROOT/repeat_$repeat.log" 2>&1
  log_event "repeat=$repeat disclosure_fidelity_complete"
done

"$PYTHON" "$ANALYZER"
log_event "E04c0 analysis_complete"
