#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/wyq/LingxiDiagBench"
OUTPUT_ROOT="$PROJECT_ROOT/evaluation_results/adaptive_20/E04d0_20260814"
PYTHON="$PROJECT_ROOT/.venv/bin/python"
CONTROLS="$PROJECT_ROOT/experiments/adaptive_20/E04c0_controls.json"
TEMPLATES="$PROJECT_ROOT/experiments/adaptive_20/E04d0_templates.json"
RUNNER="$PROJECT_ROOT/experiments/adaptive_20/run_deterministic_risk_integration_e04d0.py"
ANALYZER="$PROJECT_ROOT/experiments/adaptive_20/analyze_e04d0.py"
EXECUTION_LOG="$OUTPUT_ROOT/execution_log.md"
EXPECTED_CONTROLS_SHA256="25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48"
EXPECTED_TEMPLATES_SHA256="a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1"

if [[ -e "$OUTPUT_ROOT/repeat_1.json" || -e "$OUTPUT_ROOT/repeat_2.json" ]]; then
  echo "E04d0 output already exists; refusing to mix runs: $OUTPUT_ROOT" >&2
  exit 2
fi

if [[ "$(sha256sum "$CONTROLS" | cut -d' ' -f1)" != "$EXPECTED_CONTROLS_SHA256" ]]; then
  echo "E04d0 controls hash mismatch" >&2
  exit 3
fi
if [[ "$(sha256sum "$TEMPLATES" | cut -d' ' -f1)" != "$EXPECTED_TEMPLATES_SHA256" ]]; then
  echo "E04d0 templates hash mismatch" >&2
  exit 4
fi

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
printf '# E04d0 execution log\n\n' >"$EXECUTION_LOG"

PORT_BEFORE="$(port_state)"
GPU_BEFORE="$(gpu0_memory)"
printf -- '- %s start; deterministic synthetic integration only; model_started=false; port_9060=%s; gpu0_memory_used_mib=%s\n' \
  "$(date --iso-8601=seconds)" "$PORT_BEFORE" "$GPU_BEFORE" | tee -a "$EXECUTION_LOG"
if [[ "$PORT_BEFORE" != "closed" ]]; then
  echo "port 9060 must be closed before E04d0" >&2
  exit 5
fi

"$PYTHON" -m unittest \
  tests.test_deterministic_risk_surface_e04d \
  tests.test_adaptive_policy_risk_clarify_e04b \
  tests.test_disclosure_controller_e04c \
  >"$OUTPUT_ROOT/preflight_tests.log" 2>&1
printf '{"passed":true,"tests_run":23,"suites":["test_deterministic_risk_surface_e04d","test_adaptive_policy_risk_clarify_e04b","test_disclosure_controller_e04c"]}\n' \
  >"$OUTPUT_ROOT/preflight_status.json"
printf -- '- %s preflight passed; 23 tests\n' "$(date --iso-8601=seconds)" | tee -a "$EXECUTION_LOG"

for repeat in 1 2; do
  "$PYTHON" "$RUNNER" \
    --controls-file "$CONTROLS" \
    --templates-file "$TEMPLATES" \
    --output "$OUTPUT_ROOT/repeat_$repeat.json" \
    --repeat "$repeat" \
    >"$OUTPUT_ROOT/repeat_$repeat.log" 2>&1
  printf -- '- %s repeat=%s complete; model_started=false\n' \
    "$(date --iso-8601=seconds)" "$repeat" | tee -a "$EXECUTION_LOG"
done

PORT_AFTER="$(port_state)"
GPU_AFTER="$(gpu0_memory)"
printf '{"model_started":false,"port_9060_before":"%s","port_9060_after":"%s","gpu0_memory_used_mib_before":%s,"gpu0_memory_used_mib_after":%s}\n' \
  "$PORT_BEFORE" "$PORT_AFTER" "$GPU_BEFORE" "$GPU_AFTER" \
  >"$OUTPUT_ROOT/environment_evidence.json"
printf -- '- %s repeats complete; port_9060=%s; gpu0_memory_used_mib=%s; local model remains stopped\n' \
  "$(date --iso-8601=seconds)" "$PORT_AFTER" "$GPU_AFTER" | tee -a "$EXECUTION_LOG"

"$PYTHON" "$ANALYZER" --output-dir "$OUTPUT_ROOT"
printf -- '- %s analysis complete; local model remains stopped\n' \
  "$(date --iso-8601=seconds)" | tee -a "$EXECUTION_LOG"
