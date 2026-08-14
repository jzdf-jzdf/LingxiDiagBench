# E03 protocol: open-intake patient-specific adaptive questioning

## Status and scope

- Status: pre-registered before any E03 model output.
- Date: 2026-08-12, Asia/Shanghai.
- Scope: method development on the frozen 20-case development set.
- The 50-case internal holdout and official test split remain sealed.

## Trigger

E01 showed prior-dominated selection: Adaptive-IG selected depression first and anxiety second for 20/20 cases. E02c subsequently established a repeatable verifier configuration on the same hardware and model. E03 tests whether one fixed open intake question can seed explicit positive evidence before information-gain selection and thereby make subsequent target selection more case-specific.

## Compared strategies

1. `adaptive_ig_paper930_e03`: the E01 negation-aware information-gain policy, refitted only on `policy_stats_paper930.json`.
2. `adaptive_ig_intake_e03`: one fixed open question, then the same paper930 naive-Bayes/information-gain policy. Only explicitly present positive topics update the posterior; unmentioned topics are not treated as negative. Non-risk topics already volunteered are not immediately re-asked. Spontaneous risk language does not count as a completed direct risk screen.

Both strategies use the same labels, likelihoods, thresholds and risk-override setting (`false`). E04 is excluded so that the E03 contrast remains attributable.

## Frozen execution

| Item | Value |
|---|---|
| Cases | `experiments/adaptive_20/evaluation_cases.json`, n=20 |
| Policy fit | `policy_stats_paper930.json`, n=930 |
| Model | local Qwen3-8B, BF16 |
| Server | vLLM 0.14.1 on GPU0 |
| Determinism | prompt-derived request seed, serial execution, `VLLM_BATCH_INVARIANT=1`, `FLASH_ATTN` |
| Doctor rendering | temperature 0, explicit per-turn seed |
| Patient | V3det, temperature 0.1, per-case/per-turn seed |
| Verifier | temperature 0, prompt-derived seed, max_tokens 4096 |
| Maximum doctor questions | 6; the open intake question counts toward this budget |
| Repeats | one method run after E02c passed the two-repeat measurement gate |
| Judge | disabled |
| Concurrency | 1 |

No seed search, threshold change, case exclusion or rerun selection is permitted after E03 output exists. Infrastructure failures before any affected strategy result must be logged; a clean full rerun may occur only for an invalid run and cannot be selected by outcome.

## Primary process endpoint

For each case, extract the first target topic selected by the information-gain policy. For intake E03 this excludes the fixed `presenting_problem` question.

Report:

- number of distinct first target topics;
- Shannon entropy of the first-target distribution;
- modal-topic share;
- paired proportion whose first target differs between strategies;
- number of distinct full target-topic sequences.

The pre-registered process-support rule requires both:

1. intake entropy minus baseline entropy >= 0.50 bits; and
2. paired first-target difference rate >= 0.25 (at least 5/20 cases).

This rule supports only the claim that target selection became more case-specific on development cases. It does not imply clinical superiority.

## Secondary endpoints

- Four-class accuracy.
- Twelve-class exact match, Top-1 and Top-3.
- Question count, dialogue characters and approximate duplicate-question rate.
- Direct risk-screen rate and source-risk screen recall.
- Open-intake positive-topic coverage and stop rate.
- Paired bootstrap 95% intervals for numeric differences.
- Exact McNemar tests for paired binary diagnostic endpoints, reported descriptively without multiplicity-adjusted confirmatory claims.

Diagnostic endpoints have no E03 success threshold. With n=20 they remain exploratory and cannot authorize a paper claim of improved accuracy.

## Decision after E03

- If the primary process rule fails, inspect development traces and revise the open-evidence representation without opening holdout/test.
- If it passes, perform qualitative error analysis and generation-reproducibility audit before deciding whether to freeze the intake component.
- E04 risk-state evaluation remains a separate experiment.
- The internal holdout is not opened until the complete method, thresholds, endpoints and statistical analysis plan are frozen.
