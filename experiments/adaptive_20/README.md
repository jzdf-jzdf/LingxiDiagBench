# Adaptive interviewing experiment index

## Data partitions

- `policy_stats_paper930.json`: statistics fitted on 930 validation cases.
- `evaluation_cases.json`: 20-case development set used for E01 and method iteration.
- `internal_holdout_50.json`: frozen internal holdout; do not inspect or evaluate until the method and thresholds are frozen.
- `paper_split_manifest.json`: counts, overlap checks and leakage policy.
- The public Hugging Face snapshot queried on 2026-08-16 contains only `train=14,000` and `validation=1,000`; no published `test` split is present. Earlier "official test" language is therefore a future/unavailable boundary, not an existing confirmatory source.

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

### E03b1: revised semantic extractor gate (failed)

- Protocol/config: `E03b1_protocol.md`, `E03b1_config.json`.
- Result: controls passed 15/15 twice and raw state maps agreed 35/35, but grounded evidence and downstream state/positive agreement were 34/35; two development cases exceeded five positive topics.
- Frozen overall result: FAIL; full E03b dialogue evaluation remains unauthorized.
- Artifacts: `evaluation_results/adaptive_20/E03b1_20260814/`, including the post-hoc failure audit.

### E04: screening deadline and positive-risk state-machine ablation (not supported)

- Protocol/config: `E04_protocol.md`, `E04_config.json`; runner/analyzer/finalizer: `run_e04.sh`, `analyze_e04.py`, `finalize_e04.py`.
- New arms had 20/20 identical prefixes through screening, screened 20/20 by turn 3, and the full state machine closed 20/20 required paths.
- Full minus deadline-only path completion was +0.35, bootstrap 95% CI [0.15, 0.55], exact McNemar p=0.015625.
- Frozen overall result: NOT SUPPORTED because 3 direct-screen answers were uncertain; 14/15 pre-registered gates passed.
- Diagnosis endpoints were mixed exploratory opportunity-cost measures. Internal holdout and official test were not used.
- Artifacts: `evaluation_results/adaptive_20/E04_20260814/`, including the frozen summary, post-hoc error audit, shutdown log, and hash manifest.

### E04b0: structured response and clarification component gate (failed)

- Protocol/config/controls: `E04b0_protocol.md`, `E04b0_config.json`, `E04b0_controls.json`; the preregistration and implementation were committed before model output.
- Static parser controls passed 18/18; structured-first model controls were correct 12/12 in both repeats with no clarification.
- All 12 ambiguous-first controls instead began with a negative prefix in both repeats, so clarification triggered 0 times and all 6 hidden-positive controls became false negatives.
- Parsed status sequences agreed 24/24, but the frozen raw-plus-status exact-repeat gate was 23/24.
- Frozen overall result: FAIL; E04b1 remains unauthorized. No benchmark development case, internal holdout, or official test input was used.
- Artifacts: `evaluation_results/adaptive_20/E04b0_20260814/`, including post-hoc failure audit, shutdown evidence, and hash manifest.

### E04c0: state-controlled disclosure-fidelity gate (failed)

- Protocol/config/controls: `E04c0_protocol.md`, `E04c0_config.json`, `E04c0_controls.json`; preregistration and implementation were committed before output.
- Controller sequences, prompt isolation, requests, and strict JSON schema all passed; 96/96 JSON objects parsed.
- Free surface text matched the planned status in only 69/96 outputs, content constraints in 88/96, and required 35 fallbacks.
- The main failures were 27 missing structured-prefix delimiters and 8 post-hoc uncertainty-marker variants; raw surface repeatability was 40/48.
- Frozen overall result: FAIL; E04c1 and benchmark dialogue evaluation remain unauthorized.
- Artifacts: `evaluation_results/adaptive_20/E04c0_20260814/`, including failure decomposition, shutdown evidence, and hash manifest.

### E04d0: deterministic multi-template risk-surface integration gate (passed)

- Protocol/config/templates: `E04d0_protocol.md`, `E04d0_config.json`, `E04d0_templates.json`; preregistration and implementation were committed before formal output.
- Four frozen wording banks were crossed with all 32 E04c0 controls: 128 trajectories and 192 deterministic surface outputs per repeat.
- All 15 frozen gates passed. Both repeats had exact screening, clarification, final-route and budget behavior; policy outcomes were invariant for 32/32 controls across four banks, and 128/128 canonical trajectories agreed between repeats.
- All 24 templates passed the frozen parser/content validator. No Qwen/vLLM process, fallback, repair, benchmark case, internal holdout or official test input was used.
- The 32 active-concealment paths per repeat remained hidden-positive/observable-negative and closed negative; this is an explicit safety limitation, not successful detection.
- E04d1 is authorized only as a separately preregistered synthetic hybrid-adapter experiment. Benchmark dialogue evaluation remains unauthorized.
- Artifacts: `evaluation_results/adaptive_20/E04d0_20260814/`, including the chronological experiment record, two repeats, case table, environment evidence and hash manifest.

### E04d1: hybrid ordinary-generation/deterministic-risk integration gate (failed)

- Protocol/config/contexts: `E04d1_protocol.md`, `E04d1_config.json`, `E04d1_ordinary_contexts.json`; preregistration and implementation were committed before formal output.
- Qwen3-8B generated 32 ordinary open-intake answers per repeat; each answer was reused across four deterministic risk-template banks, yielding 128 trajectories and 192 risk surfaces per repeat.
- Frozen result: FAIL, 18/20 gates. Requests/schema/content/risk-warning isolation were 64/64, but lexical grounding was 56/64 and raw ordinary repeat agreement was 31/32 controls.
- Risk-critical signatures still agreed 128/128 across repeats; q2 screening, clarification, final route, bank invariance and six-question completion all passed exactly. This component observation does not override overall FAIL.
- Post-hoc only: 37/64 ordinary outputs contained possible unsupported elaboration markers. The frozen contexts/terms were not changed and E04d1 was not rerun.
- The model was stopped before analysis; port 9060 closed and GPU0 returned to 15 MiB. No benchmark, internal holdout or official test was used.
- The synchronous risk-policy ablation is blocked. A successor requires independent new contexts and a pre-registered fact-preservation mechanism.
- Artifacts: `evaluation_results/adaptive_20/E04d1_20260814/`, including frozen summary, raw repeats, post-hoc audit, shutdown evidence and manifest.

### E04d2: bounded fact-preserving ordinary-surface selector gate (passed)

- Sixteen independent synthetic contexts contained two frozen fact-preserving surfaces each; Qwen3-8B selected only `neutral|casual` IDs and could not emit delivered ordinary free text.
- A pre-output correction renamed the initial ordinary IDs because `colloquial` collided with a risk-bank ID; the new hash was committed before implementation or model output.
- Frozen result: PASS, 18/18 gates. Selector request/schema/lookup validity was 64/64; selector ID/raw/delivered agreement was 32/32 controls; risk-critical repeat agreement was 128/128 trajectories.
- Both repeats completed 128 trajectories and 192 deterministic risk surfaces with exact q2 screening, clarification, routing, bank invariance and six-question feasibility.
- Selection collapsed toward `neutral` (30/32 per repeat); bounded fact preservation is a construction property and does not demonstrate free-generation fidelity or rich stylistic diversity.
- The model was stopped before analysis; port 9060 closed and GPU0 returned to 15 MiB. No benchmark, internal holdout or official test was used.
- PASS authorizes only a separately pre-registered synchronous synthetic ablation on another independent context set.
- Artifacts: `evaluation_results/adaptive_20/E04d2_20260814/`, including raw repeats, selector table, chronological record, shutdown evidence and manifest.

### E05: synchronous synthetic risk-policy ablation (passed)

- Four arms synchronously isolate fitted-side IG only, q2 deadline only, deadline plus serialized follow-up, and the full structured clarification policy on 32 controls and 16 contexts independent of E04d1/E04d2.
- Frozen result: PASS, 21/21 gates. Across both repeats, selector request/schema/lookup validity was 64/64; selected ID/raw/delivered q1 agreed 32/32; risk-critical and full-policy signatures agreed 128/128.
- B-A q2 screening gain was +1.000 (95% CI [1.000, 1.000], exact p=4.656612873077393e-10); the secondary q6 coverage gain was +0.125 (CI [0.03125, 0.250], p=0.125).
- C-B required-path completion gain was +0.625 (CI [0.46875, 0.78125], p=1.9073486328125e-06). D-C final observable resolution gain was +0.250 (CI [0.09375, 0.40625], p=0.0078125).
- Risk/non-risk question totals were A 28/164, B 32/160, C 92/100, and D 96/96 per repeat. All arms used 192 total questions.
- The eight active-concealment controls remained hidden-positive/observable-negative in B--D; this is an explicit blind spot, not detection. No diagnostic or clinical endpoint was evaluated.
- A descriptive post-hoc audit kept repeats separate and found identical per-control classifications. The D-arm observable-resolution total of 24/32 decomposes into 16/32 resolved without a designed hidden--surface divergence, 8/32 persistent refusals that remain unresolved, and 8/32 hidden-positive/observable-negative active-concealment controls; these categories must not be collapsed into hidden-state recovery.
- The model was stopped before analysis; port 9060 closed and GPU0 returned to 15 MiB. Preflight passed 51 tests and the post-shutdown full suite passed 91 tests.
- No benchmark, internal holdout, or official test input was used. Artifacts: `evaluation_results/adaptive_20/E05_20260814/`.

### E06: lay Chinese risk-surface audit (design draft; not ready)

- E06 is limited to observable meaning, Chinese naturalness, context consistency, inter-rater reliability, and frozen-parser agreement. It does not evaluate clinical adequacy, triage, treatment, or safety.
- Two independent Chinese-speaking lay raters are sufficient for this surface task; their relevant background is recorded before annotation. Medical or psychology expert review is required for any later clinical claim.
- `check_readiness_e06.py` now gates pack creation. The repository draft intentionally returns NOT READY until raters, the ethics/applicability record, approved Chinese rater materials, prespecified governance, frozen source/config hashes, and a committed protocol are present.
- Locked validation additionally requires an independent custodian and separate custody. Without one, only a prespecified one-shot audit with no within-corpus revision is allowed.
- No E06 surface has been generated, no person has been recruited, and no benchmark, internal holdout, official test, or model call has been used.

### E07: safety-constrained dynamic-stopping design (draft; no effect experiment)

- This draft separates visible risk disposition from diagnostic stopping: incomplete paths continue, completed observable-positive/uncertain paths end automation with human escalation, and only observable-negative paths may enter a regular diagnostic stop gate.
- Structural invariants are fixed for design, including a q2 direct-screen deadline and separate ordinary/total question minima. Numeric confidence, information-gain, stability, budget, and non-inferiority values remain unset.
- A no-model post-hoc component audit on frozen E05 D-arm trajectories produced identical repeat signatures: 8/32 observable-positive escalations, 8/32 unresolved escalations, and 16/32 observable-negative regular-stop candidates. Eight of the latter remain known hidden-positive/observable-negative concealment controls.
- The audit does not estimate dynamic-stopping efficacy or authorize E07 model execution. E06 is deferred and natural-language/clinical claims remain excluded; candidate-split authorization, frozen prefix diagnosis, thresholds, and a committed non-inferiority plan are prerequisites.
- No benchmark dialogue, internal holdout, official test, or model call was used. Artifacts: `evaluation_results/adaptive_20/E07_stop_gate_design_audit_20260814/`.
- Literature-aligned E07 revision: question selection is separated from stopping; stopping candidates are now S0 fixed budget, S1 confidence only, S2 confidence + low IG, S3 stability enhanced, and Full risk gated. A proposed 830-fit/100-calibration split was deterministically derived only from the existing paper-fit side (25 cases per four-class label); calibration cases were not materialized, thresholds remain unset, and no model run was authorized.
- Offline replay preparation: a draft grid contains 1 S0, 15 S1, 60 S2, and 120 S3 rules (196 total). One complete six-question trajectory per case will be reused for every rule; every adaptive prefix also requires visible-risk diagnostic eligibility, stop logic is isolated from Verifier predictions, and risk-only turns cannot count toward S3 stability. Eleven replay tests pass. The model-agnostic prefix collector preserves every post-answer Doctor state, renders exactly six questions, keeps generation and Verifier token accounting separate, and passes five fake-model tests. A fail-closed E04b Doctor / deterministic Patient V3 / frozen-Verifier adapter now passes seven additional offline tests and records output, reasoning, prompt hash, and separate token totals. A zero-request real-class construction gate also passes with port 9060 closed. The code-level adapter is implemented, but runtime remains unfrozen until an authorized one-case Qwen smoke and repeat-signature check. A two-stage authorization/materialization/lifecycle path now fails before case access unless explicit authorization is recorded; the smoke ID is frozen before materialization, two repeats must match exactly, and an owned vLLM process group is stopped before analysis. Nine lifecycle tests pass; after adding seven statistical-audit tests, all E07 tests pass 53/53 and the full suite passes 177/177. Both committed authorization files remain non-authorized templates; a real template probe exited before creating output while 9060 stayed closed and GPU0 stayed at 15 MiB. No calibration case was materialized and no model was called. The benchmark tolerance and non-inferiority margin remain unset, and the official conversation generator remains unsuitable because it discards Doctor reasoning.

- Statistical feasibility audit: 96 paired-accuracy planning scenarios were generated without reading patient IDs, cases, or the holdout. At 40%--60% observable-negative eligibility, the sealed 50-case holdout yields only 20--30 paired cases. It misses even the permissive reference requirement of 40 eligible cases (10-point margin, 5% discordance, no true loss, 80% power). The holdout is therefore pipeline-audit only; the 100 cases remain calibration-only. A confirmatory noninferiority claim requires a new independent sealed source sized after a justified margin is frozen. If such a source is unavailable, E07 must be reported as exploratory and must not use a noninferiority claim.

## Reproducibility conventions

- Use GPU0 only; GPU2 may contain an unrelated process.
- Use local model `/home/wyq/models/Qwen3-8B` and vLLM environment `/home/wyq/miniconda3/envs/vllm-baichuan`.
- Use project Python `/home/wyq/LingxiDiagBench/.venv/bin/python` for evaluation code.
- Every model-serving script must stop vLLM in an EXIT/INT/TERM trap.
- Keep all failed/aborted attempts in the experiment narrative; never silently replace them.
- Do not select seeds, thresholds or runs based on holdout/test results.
