# Adaptive interviewing experiment index

## Data partitions

- `policy_stats_paper930.json`: statistics fitted on 930 validation cases.
- `evaluation_cases.json`: 20-case development set used for E01 and method iteration.
- `internal_holdout_50.json`: frozen internal holdout; do not inspect or evaluate until the method and thresholds are frozen.
- `paper_split_manifest.json`: counts, overlap checks and leakage policy.
- Official test split has not been used.

The earlier E01-only `policy_stats_e01.json` was fitted on the other 980 validation cases before the 50-case paper holdout was defined. It is retained to reproduce E01, but must not be used for post-E01 method development.

## Experiments

### E01: exploratory strategy smoke test

- Protocol/config: `E01_protocol.md`, `E01_config.json`.
- Runner: `run_e01_v2.sh` via `run_eval_det.py`.
- Analysis: `analyze_e01.py`, `analyze_policy_traces_e01.py`, `analyze_verifier_stability.py`, `build_e01_audit.py`.
- Finalizer: `finalize_e01.py`.
- Artifacts: `evaluation_results/adaptive_20/E01_20260812/`.
- Important limitation: verifier sampling was not seeded; diagnostic comparisons are exploratory.

### E02: verifier repeatability correction

- Protocol/config: `E02_protocol.md`, `E02_config.json`.
- Runner: `run_e02.sh` via `run_eval_repro.py`.
- Analysis/finalizer: `analyze_e02.py`, `finalize_e02.py`.
- Artifacts: `evaluation_results/adaptive_20/E02_20260812/`.
- Result: FAIL; fixed prompt-derived seed did not make every prediction repeatable.

### E02b/E02c: greedy and batch-invariant verifier audit

- E02b retained prompt-derived seed and set verifier temperature to zero; result: FAIL.
- E02c additionally enabled vLLM batch invariance with explicit `FLASH_ATTN`; result: PASS.
- E02c achieved 100% prediction and raw-completion agreement in all six strategy-by-task cells.
- Unified table: `evaluation_results/adaptive_20/verifier_reliability_summary/summary.md`.

### E03: open-intake experiment (primary process endpoint not supported)

- Protocol/config: `E03_protocol.md`, `E03_config.json`.
- Fair baseline: `doctor_adaptive_ig_paper930_e03.py`.
- Candidate: `doctor_adaptive_ig_intake_e03.py`.
- Runner: `run_e03.sh` via `run_eval_repro_greedy.py`.
- Analysis/finalizer: `analyze_e03.py`, `finalize_e03.py`.
- Both strategies use `policy_stats_paper930.json`; the open question counts toward the six-question budget.
- Result: first-target entropy difference 0 bits and paired first-target differences 0/20; the pre-registered criterion failed.
- Full target sequences differed in 20/20 cases only as a post-hoc downstream finding; diagnostic endpoints were mixed and remain exploratory.
- Artifacts: `evaluation_results/adaptive_20/E03_20260812/`, including `failure_mechanism.md` and `artifact_manifest.json`.

### E03b0: semantic extractor gate (failed)

- Protocol/config: `E03b0_protocol.md`, `E03b0_config.json`.
- Inputs: 20 saved E03 development open responses plus 15 synthetic controls, each run twice.
- Result: state maps and positive sets agreed 35/35; controls were 15/15 in both repeats; semantic coverage was 20/20 and recovered 6/6 lexical-empty cases.
- Frozen overall result: FAIL because evidence/raw agreement was 34/35 and one case exceeded five positive topics.
- Full E03b dialogue evaluation remains unauthorized.
- Artifacts: `evaluation_results/adaptive_20/E03b0_20260814/`.


## Candidate method not yet evaluated

- `doctor_adaptive_risk_state_e04.py`: benchmark-only risk state machine layered on E03; this is not a clinical triage system.

Candidate code and passing unit tests do not count as experimental evidence. Freeze a protocol before running E04.

## Reproducibility conventions

- Use GPU0 only; GPU2 may contain an unrelated process.
- Use local model `/home/wyq/models/Qwen3-8B` and vLLM environment `/home/wyq/miniconda3/envs/vllm-baichuan`.
- Use project Python `/home/wyq/LingxiDiagBench/.venv/bin/python` for evaluation code.
- Every model-serving script must stop vLLM in an EXIT/INT/TERM trap.
- Keep all failed/aborted attempts in the experiment narrative; never silently replace them.
- Do not select seeds, thresholds or runs based on holdout/test results.
