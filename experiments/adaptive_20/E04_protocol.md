# E04 protocol: screening deadline and positive-risk state-machine ablation

## Status and scope

- Frozen on 2026-08-14 (Asia/Shanghai), before any E04 model output.
- Development-only process experiment on the same frozen 20 cases used by E03.
- The 50-case internal holdout and official test remain sealed.
- The experiment measures simulated information acquisition, not clinical risk level, triage, or intervention quality.

## Three-arm design

1. `adaptive_ig_intake_e03`: the already frozen E03 open-intake IG output, reused by exact artifact hash and not rerun.
2. `adaptive_risk_deadline_e04`: the same open-intake IG policy, except every case receives a fixed direct risk screen no later than Doctor question 3. After the answer it returns to ordinary IG, even when the answer is positive. This is the deadline-only ablation.
3. `adaptive_risk_state_e04`: identical to arm 2 through the direct screen. A positive screen then serializes three fixed stages: method/plan/intent, behavior/recency, and factors/protective support. A negative screen returns to IG.

The two new arms must have identical dialogue prefixes through the answered direct screen for every case. Their direct-screen answer is classified by a frozen three-state parser: positive, negative, or uncertain. Uncertain answers conservatively enter the positive follow-up branch and are reported separately; zero uncertain answers is required for an unambiguous process claim.

## Frozen artifacts and execution

- Cases: `evaluation_cases.json`, n=20, SHA-256 `0cf42475e606b8d59fe6c76769207af36f91529b6c5849b97cd23d15075e193e`.
- Policy fit: `policy_stats_paper930.json`, n=930, SHA-256 `6d3839baf2aef45e013c6dfa990115962d729e1374e5ed12ae0bfffa3444213b`.
- Frozen E03 dialogue SHA-256: `c77682879a417bea21b15a65f65c321c576cd41c7c0fb7bf198f05e17373531e`.
- Frozen E03 2/4/12-class diagnosis SHA-256: `208870ce...`, `e5d606fb...`, `81de04e...` (full hashes in `E04_config.json`).
- Local Qwen3-8B, vLLM 0.14.1, BF16, GPU0, `FLASH_ATTN`, `VLLM_BATCH_INVARIANT=1`.
- Prompt-derived deterministic verifier seed; deterministic per-case/per-turn Patient V3 seed; serial requests.
- Six Doctor questions maximum; the open intake counts as question 1.
- One E04 method run after the E02c measurement gate passed. Judge disabled.

## Frozen primary process gate

E04 supports the process claim only if every condition holds:

1. All three arms contain the same 20 cases and six answered Doctor questions per case.
2. The two new arms have 20/20 exact dialogue-prefix agreement through the answered screen, 20/20 screen-turn agreement, and 20/20 screen-status agreement.
3. Both new arms screen 20/20 cases and every screen occurs by question 3.
4. At least three new-arm screens are positive and zero are uncertain.
5. The full arm completes all three required stages for every positive screen.
6. The full arm closes the required pathway for 20/20 cases: negative closes after screen; positive requires all three answered stages.
7. The full arm never asks positive-branch follow-ups after a negative screen.
8. The deadline-only arm completes zero positive branches, demonstrating that it is a valid ablation.
9. The paired all-case pathway-completion gain of full state machine minus deadline-only is at least 0.15.

No gate, parser, deadline, case, seed, prompt, or threshold may be changed after E04 output exists. No third E04 arm run or outcome-selected rerun is allowed. Infrastructure failure may be rerun only when the failed output cannot support outcome selection and the incident is logged.

## Secondary and opportunity-cost endpoints

- Direct-screen rate and first screen turn.
- Positive/negative/uncertain screen counts.
- Completion of each positive follow-up stage and overall pathway closure.
- Source-record risk-screen coverage and simulated disclosure count, evaluator-side only.
- Mean risk and non-risk question counts, total questions, characters, and duplicate rate.
- Four-class accuracy; 12-class exact, Top-1, and Top-3.
- Paired bootstrap 95% intervals and exact McNemar tests for paired binary endpoints.

Diagnosis results have no E04 success threshold and remain exploratory at n=20. Source-record risk facts are used only after dialogue generation for evaluation and are never exposed to Doctor policy decisions.

## Decision

- SUPPORT authorizes a development-set claim that the explicit state machine improved simulated risk-pathway completion under this frozen setup, together with its opportunity cost.
- NOT SUPPORTED blocks broader E04 evaluation and triggers descriptive error analysis only.
- Either outcome does not authorize a clinical safety, risk-classification, intervention-quality, internal-holdout, or test-set claim.
