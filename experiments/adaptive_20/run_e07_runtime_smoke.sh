#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/wyq/LingxiDiagBench"
PYTHON="$PROJECT_ROOT/.venv/bin/python"
VLLM_BIN="/home/wyq/miniconda3/envs/vllm-baichuan/bin/vllm"
MODEL_PATH="/home/wyq/models/Qwen3-8B"
MODEL_SPEC="Qwen3-8B@127.0.0.1:9060"
RUNNER="$PROJECT_ROOT/experiments/adaptive_20/run_runtime_smoke_e07.py"
ANALYZER="$PROJECT_ROOT/experiments/adaptive_20/analyze_runtime_smoke_e07.py"
DEFAULT_OUTPUT="$PROJECT_ROOT/evaluation_results/adaptive_20/E07_runtime_smoke_20260816"

if (( $# < 1 || $# > 2 )); then
  echo "usage: $0 AUTHORIZATION_JSON [OUTPUT_DIRECTORY]" >&2
  exit 2
fi
AUTHORIZATION_FILE="$1"
OUTPUT_ROOT="${2:-$DEFAULT_OUTPUT}"
case "$OUTPUT_ROOT" in
  "$PROJECT_ROOT"/evaluation_results/adaptive_20/E07_runtime_smoke_*) ;;
  *)
    echo "output must be a dedicated E07_runtime_smoke_* directory" >&2
    exit 2
    ;;
esac
if [[ -e "$OUTPUT_ROOT" ]]; then
  echo "refusing to mix with or overwrite an existing smoke directory" >&2
  exit 3
fi

cd "$PROJECT_ROOT"
# This is intentionally first: no GPU check, output creation, or model launch
# can occur until explicit authorization and materialized-case hashes validate.
"$PYTHON" "$RUNNER" \
  --authorization "$AUTHORIZATION_FILE" \
  --validate-only

port_state() {
  if [[ -n "$(ss -H -ltn 'sport = :9060')" ]]; then
    printf 'open'
  else
    printf 'closed'
  fi
}

gpu0_memory() {
  nvidia-smi --id=0 --query-gpu=memory.used \
    --format=csv,noheader,nounits | tr -d '[:space:]'
}

PORT_BEFORE="$(port_state)"
GPU_BEFORE="$(gpu0_memory)"
if [[ "$PORT_BEFORE" != "closed" ]]; then
  echo "port 9060 must be closed before E07 smoke" >&2
  exit 4
fi
if (( GPU_BEFORE > 100 )); then
  echo "GPU0 must be idle before E07 smoke; observed ${GPU_BEFORE} MiB" >&2
  exit 5
fi

mkdir -p "$OUTPUT_ROOT"
EXECUTION_LOG="$OUTPUT_ROOT/execution_log.md"
printf '# E07 one-case runtime smoke execution log\n\n' >"$EXECUTION_LOG"
VLLM_PID=""

log_event() {
  printf -- '- %s %s\n' "$(date --iso-8601=seconds)" "$*" | tee -a "$EXECUTION_LOG"
}

stop_model() {
  if [[ -z "$VLLM_PID" ]]; then
    return
  fi
  if kill -0 -- "-$VLLM_PID" 2>/dev/null; then
    kill -INT -- "-$VLLM_PID" 2>/dev/null || true
    for _ in $(seq 1 60); do
      if ! kill -0 -- "-$VLLM_PID" 2>/dev/null; then
        break
      fi
      sleep 1
    done
    if kill -0 -- "-$VLLM_PID" 2>/dev/null; then
      kill -TERM -- "-$VLLM_PID" 2>/dev/null || true
    fi
  fi
  wait "$VLLM_PID" 2>/dev/null || true
  VLLM_PID=""
}

cleanup() {
  status=$?
  trap - EXIT INT TERM
  stop_model
  if [[ -f "$EXECUTION_LOG" ]]; then
    log_event "exit_status=$status; owned model process group stopped"
  fi
  exit "$status"
}
trap cleanup EXIT INT TERM

log_event "authorization passed; port_9060=$PORT_BEFORE; gpu0_memory_used_mib=$GPU_BEFORE"
"$PYTHON" -m unittest \
  tests.test_runtime_adapters_e07 \
  tests.test_collect_prefix_trajectories_e07 \
  tests.test_replay_stopping_e07 \
  >"$OUTPUT_ROOT/preflight_tests.log" 2>&1
printf '{"passed":true,"model_called":false}\n' \
  >"$OUTPUT_ROOT/preflight_status.json"
log_event "offline preflight tests passed"

export CUDA_VISIBLE_DEVICES=0
export VLLM_BATCH_INVARIANT=1
export EXPERIMENT_SEED=20260812
setsid env VLLM_WORKER_MULTIPROC_METHOD=spawn "$VLLM_BIN" serve "$MODEL_PATH" \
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
  if curl -fsS --max-time 2 http://127.0.0.1:9060/health >/dev/null 2>&1; then
    healthy=true
    break
  fi
  if ! kill -0 -- "-$VLLM_PID" 2>/dev/null; then
    wait "$VLLM_PID"
    exit $?
  fi
  sleep 1
done
if [[ "$healthy" != true ]]; then
  log_event "model health timeout"
  exit 6
fi
log_event "model healthy; owned_process_group=$VLLM_PID"

for repeat in 1 2; do
  log_event "repeat=$repeat shared_trajectory_start"
  "$PYTHON" "$RUNNER" \
    --authorization "$AUTHORIZATION_FILE" \
    --repeat "$repeat" \
    --model "$MODEL_SPEC" \
    --output "$OUTPUT_ROOT/repeat_$repeat.json" \
    >"$OUTPUT_ROOT/repeat_$repeat.log" 2>&1
  log_event "repeat=$repeat shared_trajectory_complete"
done

stop_model
for _ in $(seq 1 60); do
  if [[ "$(port_state)" == "closed" ]] && (( $(gpu0_memory) <= 100 )); then
    break
  fi
  sleep 1
done
PORT_AFTER="$(port_state)"
GPU_AFTER="$(gpu0_memory)"
if [[ "$PORT_AFTER" != "closed" ]] || (( GPU_AFTER > 100 )); then
  log_event "shutdown verification failed; port_9060=$PORT_AFTER; gpu0_memory_used_mib=$GPU_AFTER"
  exit 7
fi
printf '{"model_started":true,"model_stopped":true,"port_9060_before":"%s","port_9060_after_shutdown":"%s","gpu0_idle_before":true,"gpu0_idle_after_shutdown":true,"gpu0_memory_used_mib_before":%s,"gpu0_memory_used_mib_after_shutdown":%s}\n' \
  "$PORT_BEFORE" "$PORT_AFTER" "$GPU_BEFORE" "$GPU_AFTER" \
  >"$OUTPUT_ROOT/environment_evidence.json"
log_event "model shutdown verified before analysis; port_9060=$PORT_AFTER; gpu0_memory_used_mib=$GPU_AFTER"

"$PYTHON" "$ANALYZER" --output-dir "$OUTPUT_ROOT" \
  >"$OUTPUT_ROOT/analysis.log" 2>&1
log_event "repeat signature audit passed; no threshold selected"

"$PYTHON" -m unittest discover -s tests -p 'test_*.py' \
  >"$OUTPUT_ROOT/full_tests.log" 2>&1
printf '{"passed":true,"model_stopped_before_tests":true}\n' \
  >"$OUTPUT_ROOT/full_test_status.json"
log_event "full regression passed with model stopped"

sha256sum \
  "$OUTPUT_ROOT/repeat_1.json" \
  "$OUTPUT_ROOT/repeat_2.json" \
  "$OUTPUT_ROOT/environment_evidence.json" \
  "$OUTPUT_ROOT/smoke_summary.json" \
  >"$OUTPUT_ROOT/artifact_manifest.sha256"
log_event "smoke complete; runtime remains unfrozen pending review"
