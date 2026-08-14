# E05 experiment record

## Question and frozen boundary

E05 is the first fully pre-registered synchronous four-arm risk-policy ablation after the E04d0 and E04d2 component gates passed. It isolates a q2 screen deadline, serialized follow-up, and structured clarification while holding q1, observable disclosure plans, risk wording, budget, fitted statistics, and answer oracles fixed.

- Project preregistration commit: `0ccefd0`.
- AcademicSearch preregistration commit: `df9a6df`.
- Pre-output bootstrap clarification: AcademicSearch `fe19b36`; project clarification is included in implementation commit `9060c75`.
- Frozen implementation commit: `9060c75`.
- Controls SHA-256: `25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48`.
- Risk templates SHA-256: `a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1`.
- E05 bounded surfaces SHA-256: `c924e888ee9babb518a8dc96289884618c5948d2dfbfb282aed90852d123985a`.
- E05 assignments SHA-256: `ca7888ae69be4fdb8b542cabbb29883871120826b25de4c505b445c9c0e9ac1f`.
- Fitted-side paper930 statistics SHA-256: `6d3839baf2aef45e013c6dfa990115962d729e1374e5ed12ae0bfffa3444213b`.
- Excluded: benchmark development dialogues, internal holdout, official test, E04d1/E04d2 contexts as effect-estimation cases, and raw fitted cases.

## Pre-output audit trail

Sixteen new context IDs and 32 new surface strings were exactly disjoint from E04d1 and E04d2. Static auditing checked three exact fact terms, length, role labels, risk-warning terms, assignments, and all 12 topic detectors.

The first neutral surface initially contained “一段时间”, then “开始”; each alone made its topic vector differ from the casual candidate through `course_history`. Both were removed before implementation or E05 model output. The final 16/16 surface pairs had identical topic vectors, and the final input hash above was committed in the initial E05 preregistration.

During implementation testing, finite 10,000-sample seeded bootstrap endpoints differed by one 1/32 step when the same empirical difference multiset was reordered. Before model output, paired differences were therefore canonicalized by descending value before resampling. This removes dependence on arbitrary control-ID ordering and reproduces the already pre-registered design-audit intervals. No endpoint, seed, replicate count, threshold, or gate changed.

## Execution chronology

1. The no-model design audit predicted all four paired contrasts and arm-level opportunity costs before preregistration.
2. The implementation passed a fake-selector end-to-end 21/21 analyzer smoke test, 51/51 targeted preflight tests, and 91/91 repository tests before formal execution.
3. Formal execution began at 2026-08-14 13:48:00 +08:00. Port 9060 was closed and GPU0 used 15 MiB.
4. Preflight passed 51/51. Qwen3-8B became healthy at 13:48:42 on GPU0.
5. Repeat 1 completed at 13:48:56 and repeat 2 at 13:49:09. Each repeat used 32 selector calls and constructed four arms × 32 controls = 128 trajectories.
6. vLLM was stopped before any frozen analysis. At 13:49:10, port 9060 was closed and GPU0 had returned to 15 MiB.
7. The full repository suite passed 91/91 with the model stopped. Frozen analysis completed at 13:49:23 and returned PASS 21/21.
8. No output-informed input, policy, oracle, metric, threshold, seed, parser, or rerun change occurred.

## Frozen result

Decision: **PASS (21/21 gates)**.

All 64 prompts were isolated, all requests/schema/IDs succeeded, and all delivered q1 strings were exact frozen lookups without fallback, repair, regeneration, free text, rewriting, or hand selection. Both repeats selected `neutral=26` and `casual=6`; selected ID, raw JSON, and delivered surface agreed 32/32 across repeats.

| Contrast | Observed paired gain | 95% CI | exact two-sided p | Frozen expectation |
|---|---:|---:|---:|---:|
| B-A q2 screen | +1.000 | [1.000, 1.000] | 4.656612873077393e-10 | exact |
| B-A q6 screen (secondary) | +0.125 | [0.03125, 0.250] | 0.125 | exact |
| C-B path completion | +0.625 | [0.46875, 0.78125] | 1.9073486328125e-06 | exact |
| D-C observable resolution | +0.250 | [0.09375, 0.40625] | 0.0078125 | exact |

The B-A q6 comparison is not statistically significant and is retained as the pre-registered secondary coverage result. The q2 result shows that the deadline changes timing for all controls, while its marginal six-question coverage gain is only four controls because fitted-side IG already screens 28/32 by q6.

C increases required-path completion from 12/32 to 32/32 by asking three follow-up stages after all 20 initially nonnegative screens. D leaves completion at 32/32 but resolves the final observable state for the eight reluctant-then-disclose controls; persistent refusal remains uncertain in all eight controls.

## Opportunity cost and failure boundary

Every arm uses 192 total answered questions per repeat. Risk/non-risk allocation shifts from A 28/164 to B 32/160, C 92/100, and D 96/96. Therefore the strongest path-completion configuration spends half of its fixed budget on risk questions in this constructed control mixture. E05 provides no diagnostic endpoint with which to claim that this tradeoff is clinically or diagnostically optimal.

All active-concealment controls in B--D remain hidden-positive but observable-negative and close the negative branch. Exact divergence labeling makes the limitation auditable; it does not solve it. Persistent refusal also remains unresolved despite clarification and follow-up.

## Decision

E05 supports three component-level causal statements only in this frozen synchronous synthetic construction: the deadline guarantees q2 screening, serialized follow-up closes initially nonnegative paths, and one structured clarification resolves willing-but-initially-reluctant controls. All claims must report ordinary-question opportunity cost and the active-concealment blind spot.

E05 does not authorize clinical-safety, real-patient, diagnosis-accuracy, hidden-risk-detection, benchmark, internal-holdout, or official-test claims. Any next experiment requires a new question and separate preregistration; these E05 controls must not be reused as unseen effect-estimation cases.
