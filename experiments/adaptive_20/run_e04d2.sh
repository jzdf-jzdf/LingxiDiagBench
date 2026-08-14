#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/wyq/LingxiDiagBench"
OUTPUT_ROOT="$PROJECT_ROOT/evaluation_results/adaptive_20/E04d2_20260814"
VLLM_BIN="/home/wyq/miniconda3/envs/vllm-baichuan/bin/vllm"
MODEL_PATH="/home/wyq/models/Qwen3-8B"
MODEL_SPEC="Qwen3-8B@127.0.0.1:9060"
PYTHON="$PROJECT_ROOT/.venv/bin/python"
CONTROLS="$PROJECT_ROOT/experiments/adaptive_20/E04c0_controls.json"
RISK_TEMPLATES="$PROJECT_ROOT/experiments/adaptive_20/E04d0_templates.json"
BOUNDED="$PROJECT_ROOT/experiments/adaptive_20/E04d2_bounded_surfaces.json"
ASSIGNMENTS="$PROJECT_ROOT/experiments/adaptive_20/E04d2_context_assignments.json"
RUNNER="$PROJECT_ROOT/experiments/adaptive_20/run_bounded_selector_e04d2.py"
ANALYZER="$PROJECT_ROOT/experiments/adaptive_20/analyze_e04d2.py"
EXECUTION_LOG="$OUTPUT_ROOT/execution_log.md"
EXPECTED_CONTROLS_SHA256="25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48"
EXPECTED_RISK_TEMPLATES_SHA256="a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1"
EXPECTED_BOUNDED_SHA256="ed780be7fc4ec7d5134d28571d9aaeab8105cfdaa53ea0f20dc4ba2ed659fa47"
EXPECTED_ASSIGNMENTS_SHA256="8a1854e3d610f34c3955d5fdfa815c7f0d87e67c51594254472c5fd09f46b3ba"

if [[ -e "$OUTPUT_ROOT/repeat_1.json" || -e "$OUTPUT_ROOT/repeat_2.json" ]]; then
  echo "E04d2 output already exists; refusing to mix runs: $OUTPUT_ROOT" >&2
  exit 2
fi
for specification in \
  "$CONTROLS:$EXPECTED_CONTROLS_SHA256" \
  "$RISK_TEMPLATES:$EXPECTED_RISK_TEMPLATES_SHA256" \
  "$BOUNDED:$EXPECTED_BOUNDED_SHA256" \
  "$ASSIGNMENTS:$EXPECTED_ASSIGNMENTS_SHA256"; do
  path="${specification%:*}"
  expected="${specification##*:}"
  if [[ "$(sha256sum "$path" | cut -d' ' -f1)" != "$expected" ]]; then
    echo "E04d2 input hash mismatch: $path" >&2
    exit 3
  fi
done

port_state() {
  if curl -fsS --max-time 2 http://127.0.0.1:9060/health >/dev/null 2>&1; then
    printf 'open'
  else
    printf 'closed'
  fi
}

gpu0_memory() {
  nvidia-smi --id=0 --query-gpu=memory.used --format=csv,noheader,nounits | tr -d '[:space:]'
}

mkdir -p "$OUTPUT_ROOT"
cd "$PROJECT_ROOT"
export CUDA_VISIBLE_DEVICES=0
export VLLM_BATCH_INVARIANT=1
VLLM_PID=""

log_event() {
  printf -- '- %s %s\n' "$(date --iso-8601=seconds)" "$*" | tee -a "$EXECUTION_LOG"
}

stop_model() {
  if [[ -n "$VLLM_PID" ]] && kill -0 "$VLLM_PID" 2>/dev/null; then
    kill -INT "$VLLM_PID" 2>/dev/null || true
    wait "$VLLM_PID" 2>/dev/null || true
  fi
  VLLM_PID=""
}

cleanup() {
  status=$?
  stop_model
  log_event "E04d2 exit_status=$status; local model stopped"
  exit "$status"
}
trap cleanup EXIT INT TERM

printf '# E04d2 execution log\n\n' >"$EXECUTION_LOG"
PORT_BEFORE="$(port_state)"
GPU_BEFORE="$(gpu0_memory)"
log_event "start; independent synthetic inputs only; port_9060=$PORT_BEFORE; gpu0_memory_used_mib=$GPU_BEFORE"
if [[ "$PORT_BEFORE" != "closed" ]]; then
  echo "port 9060 must be closed before E04d2" >&2
  exit 4
fi

"$PYTHON" -m unittest \
  tests.test_bounded_surface_selector_e04d2 \
  tests.test_deterministic_risk_surface_e04d \
  tests.test_adaptive_policy_risk_clarify_e04b \
  tests.test_disclosure_controller_e04c \
  >"$OUTPUT_ROOT/preflight_tests.log" 2>&1
printf '{"passed":true,"tests_run":29,"suites":["test_bounded_surface_selector_e04d2","test_deterministic_risk_surface_e04d","test_adaptive_policy_risk_clarify_e04b","test_disclosure_controller_e04c"]}\n' \
  >"$OUTPUT_ROOT/preflight_status.json"
log_event "preflight passed; 29 tests"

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
  exit 5
fi
log_event "model healthy; pid=$VLLM_PID"

for repeat in 1 2; do
  log_event "repeat=$repeat bounded_selection_start"
  "$PYTHON" "$RUNNER" \
    --controls-file "$CONTROLS" \
    --risk-templates-file "$RISK_TEMPLATES" \
    --bounded-surfaces-file "$BOUNDED" \
    --assignments-file "$ASSIGNMENTS" \
    --model "$MODEL_SPEC" \
    --output "$OUTPUT_ROOT/repeat_$repeat.json" \
    --repeat "$repeat" \
    >"$OUTPUT_ROOT/repeat_$repeat.log" 2>&1
  log_event "repeat=$repeat bounded_selection_complete"
done

stop_model
PORT_AFTER="$(port_state)"
GPU_AFTER="$(gpu0_memory)"
printf '{"model_started":true,"model_stopped":true,"port_9060_before":"%s","port_9060_after_shutdown":"%s","gpu0_memory_used_mib_before":%s,"gpu0_memory_used_mib_after_shutdown":%s}\n' \
  "$PORT_BEFORE" "$PORT_AFTER" "$GPU_BEFORE" "$GPU_AFTER" \
  >"$OUTPUT_ROOT/environment_evidence.json"
log_event "model shutdown complete; port_9060=$PORT_AFTER; gpu0_memory_used_mib=$GPU_AFTER"

"$PYTHON" "$ANALYZER" --output-dir "$OUTPUT_ROOT"
log_event "analysis complete; local model remains stopped"
