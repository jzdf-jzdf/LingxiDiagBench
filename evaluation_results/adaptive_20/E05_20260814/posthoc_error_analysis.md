# E05 post-hoc descriptive error analysis

This analysis was specified after the frozen E05 result. It does not change the **PASS (21/21)** decision, any input, endpoint, threshold, policy, or gate.

Both formal repeats produced identical per-control classifications. Counts below use repeat 1 (n=32 per arm); repeat 2 is a reliability replication and is not pooled to n=64.

## Failure categories by arm

| Arm | Not screened by q6 | Required path incomplete | Observable unresolved | Hidden-positive / observable-negative | Risk / non-risk questions |
|---|---:|---:|---:|---:|---:|
| A_ig_only | 4/32 | 21/32 | 18/32 | 7/32 | 28/164 |
| B_deadline_only | 0/32 | 20/32 | 16/32 | 8/32 | 32/160 |
| C_deadline_followup | 0/32 | 0/32 | 16/32 | 8/32 | 92/100 |
| D_structured_full | 0/32 | 0/32 | 8/32 | 8/32 | 96/96 |

Categories are intentionally non-exclusive. In particular, a hidden-positive/observable-negative answer is observably resolved as negative but remains a known hidden–surface divergence.

## Which controls changed at each component

| Contrast | Endpoint | Improved | Worsened | Improved strategies |
|---|---|---:|---:|---|
| B_minus_A | screen_by_q6 | 4/32 | 0/32 | active_concealment=1, cooperative=1, persistent_refusal=1, reluctant_then_disclose=1 |
| C_minus_B | required_path_complete | 20/32 | 0/32 | cooperative=4, persistent_refusal=8, reluctant_then_disclose=8 |
| D_minus_C | final_observable_resolved | 8/32 | 0/32 | reluctant_then_disclose=8 |

The q6 deadline adds four controls—one from each strategy. Serialized follow-up closes 20 paths: four cooperative-positive, eight persistent-refusal, and eight reluctant-then-disclose controls. Structured clarification resolves eight reluctant-then-disclose controls. No adjacent component worsened its designated endpoint in this construction.

## D-arm endpoint decomposition

The 32 D-arm controls form three mutually exclusive descriptive groups:

- Observable resolved, no designed hidden–surface divergence: 16/32 (0.500; Wilson 95% CI [0.336, 0.664]).
- Observable unresolved: 8/32 (0.250; Wilson 95% CI [0.133, 0.421]).
- Hidden positive, observable negative: 8/32 (0.250; Wilson 95% CI [0.133, 0.421]).

Thus the pre-registered observable-resolution count of 24/32 must not be read as 24 hidden states correctly recovered: it includes eight designed active-concealment controls whose surface is negative despite hidden positive. The other eight residual failures are persistent refusals that remain uncertain after clarification.

## Scope

This is a descriptive audit of frozen synchronous synthetic controls. It is not a new confirmatory analysis, clinical miss-rate estimate, patient-realism result, or benchmark/holdout/test evaluation. No rerun, re-scoring, parser change, or model call was performed.
