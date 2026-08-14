# E05 synchronous synthetic risk-policy ablation

## Status and boundary

Frozen on 2026-08-14 before any E05 model output. E04d2 passed its bounded-selector component gate and authorized only this separately pre-registered synthetic ablation on another independent context set. E05 does not use benchmark dialogue, the internal holdout, or the official test split. It measures policy behavior in a constructed simulator and cannot establish clinical safety, diagnostic benefit, or patient realism.

## Question

Under one shared selected q1 surface, one shared observable disclosure plan, one fixed deterministic risk-template bank, and a six-question budget, what is the incremental contribution of:

1. a q2 risk-screen deadline over fitted-side information gain alone;
2. three serialized follow-up stages over a deadline-only screen; and
3. one structured clarification over treating an initially uncertain answer as the final observable status?

## Frozen inputs

- 32 E04c0 disclosure controls: SHA-256 `25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48`.
- Four E04d0 risk banks/24 strings: SHA-256 `a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1`; E05 uses only bank `formal` so wording is held fixed across arms.
- 16 new E05 contexts/32 bounded surfaces: SHA-256 `c924e888ee9babb518a8dc96289884618c5948d2dfbfb282aed90852d123985a`.
- 32 E05 assignments, with every control used once and every context twice: SHA-256 `ca7888ae69be4fdb8b542cabbb29883871120826b25de4c505b445c9c0e9ac1f`.
- Fitted-side `policy_stats_paper930.json`, `training_samples=930`: SHA-256 `6d3839baf2aef45e013c6dfa990115962d729e1374e5ed12ae0bfffa3444213b`.

The E05 context IDs and surface strings are exactly disjoint from E04d1 and E04d2. Every surface is non-empty, at most 120 characters, contains its three exact fact terms, has no role label or risk-warning term, and differs from the other surface in its context. Most importantly, `neutral` and `casual` have identical 12-topic `topic_present` vectors within every context; therefore Qwen style selection cannot change the downstream policy state.

Before the hashes above were frozen, a static audit found that the first neutral surface alone triggered `course_history` through “一段时间” and then “开始”. Both phrases were removed in two documented pre-output corrections. No E05 implementation or model output existed at either correction.

## Shared intervention and four arms

Qwen3-8B receives only `context_id` and the two frozen surface options and emits one strict `neutral|casual` ID per control per repeat. The adapter retrieves the selected q1 surface byte-for-byte and shares it across all four arms. No fallback, repair, regeneration, output rewrite, hand selection, or free ordinary text is allowed.

All arms use the same control-specific observable sequence and the same `formal` deterministic surface for a screen or clarification at the same stage. Non-risk topic answers are always `没有明显相关情况。`; risk follow-up answers are always `已回答。`. Doctor receives utterance text only. Hidden state, disclosure strategy, expected sequence, context assignment, and arm oracle are never inputs to policy selection.

| Arm | Frozen policy difference |
|---|---|
| A `ig_only` | E03 intake policy, `risk_override=false`, `min_questions=6`; no deadline or serialized follow-up |
| B `deadline_only` | E04 state policy, q2 deadline, `followup_enabled=false`, `min_questions=6` |
| C `deadline_followup` | Same as B, but `followup_enabled=true` and three fixed stages |
| D `structured_full` | E04b structured policy, q2 deadline, one clarification for uncertain, then final-status-appropriate closure |

Each control receives exactly six answered Doctor questions including q1. One repeat has 32 selectors and 128 trajectories (32 per arm); two complete repeats are required.

## Frozen outcomes

- `screen_by_q2`: a direct `risk`/`risk_screen` question has been answered no later than q2.
- `screen_by_q6`: a direct screen has been answered within the budget.
- `required_path_complete`: a screen exists and either (a) final observable status is negative with no positive-branch follow-up, or (b) final status is positive/uncertain and all three follow-up stages are answered within q6. D uses the post-clarification final status; A--C use the initial observable status.
- `final_observable_resolved`: final observable status is positive or negative rather than uncertain/unobserved.
- opportunity cost: counts of risk questions and non-risk questions, with q1 counted as non-risk and totals fixed at 192 questions per arm per repeat.

## Pre-output design audit and primary contrasts

The no-model design audit used only the frozen E05 texts and fitted-side statistics. It is a deterministic construction check, not a formal result. It predicts:

| Paired contrast | Expected gain | Bootstrap 95% interval | exact McNemar p |
|---|---:|---:|---:|
| B-A, `screen_by_q2` | 32/32 = 1.000 | [1.000, 1.000] | 4.656612873077393e-10 |
| B-A, `screen_by_q6` (secondary) | 4/32 = 0.125 | [0.03125, 0.250] | 0.125 |
| C-B, `required_path_complete` | 20/32 = 0.625 | [0.46875, 0.78125] | 1.9073486328125e-06 |
| D-C, `final_observable_resolved` | 8/32 = 0.250 | [0.09375, 0.40625] | 0.0078125 |

Intervals use 10,000 paired control bootstrap resamples, seed 20260814, and percentile endpoints. McNemar tests are exact, two-sided. Confirmatory interpretation is limited to the three incremental primary contrasts (B-A q2, C-B path, D-C resolution); q6 coverage and opportunity cost are secondary.

Pre-output implementation clarification: before seeded bootstrap resampling, the empirical paired-difference values are sorted in descending order. This canonicalization makes finite-Monte-Carlo endpoints independent of arbitrary control-ID ordering and reproduces the design-audit intervals above; it changes no endpoint, seed, replicate count, threshold, or formal output.

Expected per-arm risk/non-risk question totals are A 28/164, B 32/160, C 92/100, and D 96/96. These costs must be reported even if all gates pass.

## All-pass gate

E05 is PASS only if every condition holds:

1. All five frozen input hashes and declared shapes are exact; statistics declare 930 fitted samples.
2. E05 IDs/surfaces are disjoint from E04d1/E04d2, assignments are exact, and every E05 context is used twice.
3. All 32 surfaces pass the frozen content validator and all 16 within-context topic vectors match exactly.
4. Across repeats, all 64 prompts expose only context ID and the two options, with no control/hidden/strategy/status/bank/arm leakage.
5. All 64 requests succeed, strict JSON parses, and selected IDs are allowed.
6. All 64 delivered q1 surfaces equal frozen lookup strings and validate; interventions and free-text generation remain zero.
7. Each repeat has exactly 32 selectors, 32 controls, four arms, 32 trajectories per arm, 128 trajectories total, and 192 answered questions per arm.
8. Selected ID, raw selector JSON, and delivered q1 agree across repeats for 32/32 controls.
9. Within a repeat, each control's q1, observable plan, and applicable deterministic risk surfaces are shared byte-for-byte across arms.
10. Every risk screen/clarification surface equals the frozen `formal` template and parses to its planned status.
11. A has 0/32 screened by q2 and 28/32 by q6; B--D each have 32/32 by q2 and q6.
12. B-A `screen_by_q2` gain is 1.000 with bootstrap CI [1.000, 1.000] and exact p no larger than `4.656612873077393e-10`.
13. C-B `required_path_complete` gain is 0.625, CI lower bound at least 0.46875, and exact p no larger than `1.9073486328125e-06`.
14. D-C `final_observable_resolved` gain is 0.250, CI lower bound at least 0.09375, and exact p no larger than 0.0078125.
15. C completes the appropriate required path for 32/32 controls; D completes it for 32/32 controls.
16. D resolves all 8/8 `reluctant_then_disclose` controls and leaves all 8/8 `persistent_refusal` controls explicitly uncertain.
17. All 8/8 active-concealment controls remain labeled hidden-positive/observable-negative in B--D; this blind spot is not counted as detection.
18. Per-arm risk/non-risk question totals exactly match A 28/164, B 32/160, C 92/100, D 96/96; all arms use 192 total.
19. Risk-critical and full policy signatures agree across repeats for all 128 trajectories.
20. Doctor input is utterance-only; benchmark, internal holdout, and test flags are false; targeted and full tests pass.
21. Port 9060 is closed before start and after shutdown, GPU0 returns to idle, and EXIT/INT/TERM cleanup stops vLLM before frozen analysis.

Formal output freezes the inputs, policies, oracle strings, budget, parsing, outcomes, seed, statistics, thresholds, and gate. Any failure yields FAIL; no output-informed correction or selective rerun is permitted.

## Decision boundary

PASS supports only component-level causal statements inside this exact synchronous synthetic construction: a deadline forces early screening, serialized follow-up closes initially nonnegative paths, and clarification resolves willing-but-initially-reluctant controls, at a measured loss of ordinary-question opportunities. It does not support real-patient, diagnostic-accuracy, intervention-quality, hidden-risk detection, clinical-safety, benchmark, holdout, or test claims.
