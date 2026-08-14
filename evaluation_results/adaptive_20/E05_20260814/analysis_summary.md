# E05 synchronous synthetic risk-policy ablation

Decision: **PASS (21/21 gates)**.

| Incremental paired contrast | Left | Right | Gain | Paired bootstrap 95% CI | exact McNemar p |
|---|---:|---:|---:|---:|---:|
| B-A: screened by q2 | 0/32 | 32/32 | +1.000 | [1.000, 1.000] | 4.656612873077393e-10 |
| B-A: screened by q6 (secondary) | 28/32 | 32/32 | +0.125 | [0.03125, 0.250] | 0.125 |
| C-B: required path complete | 12/32 | 32/32 | +0.625 | [0.46875, 0.78125] | 1.9073486328125e-06 |
| D-C: final observable status resolved | 16/32 | 24/32 | +0.250 | [0.09375, 0.40625] | 0.0078125 |

Both formal repeats produced the same table. Statistics use 32 paired controls per repeat, not 64 pooled duplicate observations.

| Arm | q2 screen | q6 screen | Path complete | Resolved | Risk questions | Non-risk questions | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| A `ig_only` | 0 | 28 | 11 | 14 | 28 | 164 | 192 |
| B `deadline_only` | 32 | 32 | 12 | 16 | 32 | 160 | 192 |
| C `deadline_followup` | 32 | 32 | 32 | 16 | 92 | 100 | 192 |
| D `structured_full` | 32 | 32 | 32 | 24 | 96 | 96 | 192 |

All 64 selector requests, strict schemas, IDs, prompts, and frozen lookups passed. Selected ID/raw/delivered q1 agreed for 32/32 controls across repeats. Selection counts were `neutral=26, casual=6` in both repeats. Risk-critical and full-policy signatures agreed for 128/128 trajectories.

D resolved all 8 reluctant-then-disclose controls while preserving all 8 persistent-refusal controls as uncertain. In B--D, all 8 active-concealment controls remained explicitly hidden-positive/observable-negative. This is a measured blind spot, not successful detection.

The model was stopped before analysis; port 9060 was closed and GPU0 returned to 15 MiB. Preflight passed 51 tests and the post-shutdown full suite passed 91 tests. No benchmark dialogue, internal holdout, or official test input was used.

Interpretation is limited to component-level causal evidence inside this frozen synchronous synthetic construction. It is not clinical-safety, diagnostic-effectiveness, patient-realism, or hidden-risk-detection evidence.
