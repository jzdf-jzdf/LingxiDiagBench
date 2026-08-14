# E04d0 experiment record

## Question and frozen boundary

E04d0 tested whether safety-critical risk-screen and clarification responses can be removed from free generation and replaced by a deterministic, multi-template Patient adapter without changing the E04b Doctor policy path. It is a synthetic mechanics gate, not a benchmark or clinical-effectiveness evaluation.

- Preregistration commit: `34eb584`.
- Frozen implementation commit: `5b84fa7`.
- Frozen controls: E04c0, SHA-256 `25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48`.
- Frozen templates: SHA-256 `a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1`.
- Inputs: 32 synthetic controls, four template banks and 24 unique strings.
- Excluded: paper930, 20 development dialogues, internal holdout, official test, model-generated E04b0/E04c0 responses.

The design followed the observed failure chain: E04b0 did not reliably elicit the requested structured/ambiguous response behavior; E04c0 constrained JSON structure but free-string status fidelity remained 69/96 with 35 fallbacks. E04d0 therefore made the risk-surface realization deterministic while keeping four wording banks to test surface invariance.

## Implementation and execution chronology

1. The protocol, configuration and template bank were frozen and committed before implementation or formal output.
2. A deterministic adapter was added with only three inputs: bank ID, planned observable status and stage. It has no hidden-risk-state or disclosure-strategy input.
3. The adapter output was passed to the existing E04b structured parser and policy. Doctor received only the utterance.
4. Development checks passed 23 targeted tests and a temporary 128-trajectory dry-run. The full repository suite then passed 64/64 before the implementation freeze commit.
5. Formal execution began at 2026-08-14 12:51:23 +08:00. Port 9060 was closed and GPU0 used 15 MiB.
6. Formal preflight passed 23/23 targeted tests. Two deterministic repeats then ran without starting Qwen/vLLM.
7. At 12:51:38, port 9060 remained closed and GPU0 remained at 15 MiB. Frozen analysis completed at 12:51:43.
8. The first finalizer invocation used a relative `--output-dir`; the finalizer expected a path under the absolute repository root and raised `ValueError` before writing `artifact_manifest.json`. No trajectory or analysis output changed. It was rerun unchanged with the absolute output path and succeeded. This operational error does not affect a frozen gate but is retained for reproducibility.

## Frozen results

Decision: **PASS (15/15 gates)**.

| Measure | Repeat 1 | Repeat 2 | Frozen requirement |
|---|---:|---:|---:|
| Complete trajectories | 128/128 | 128/128 | 128/128 each |
| Surface outputs | 192 | 192 | 192 each |
| Direct screen at q2 | 128/128 | 128/128 | 128/128 each |
| Clarification behavior exact | 128/128 | 128/128 | 128/128 each |
| Final status/route/unresolved/divergence exact | 128/128 | 128/128 | 128/128 each |
| Positive or unresolved paths completing three follow-ups by q6 | 64/64 | 64/64 | 64/64 each |
| Observable-negative paths with zero positive follow-up | 64/64 | 64/64 | 64/64 each |
| Active-concealment paths explicitly labeled and closed negative | 32/32 | 32/32 | 32/32 each |
| Controls invariant across four banks | 32/32 | 32/32 | 32/32 each |
| No generation/fallback/repair/data leakage/hidden exposure | 128/128 | 128/128 | 128/128 each |

All 24/24 templates passed the frozen parser and content validator. Canonical trajectory agreement between repeats was 128/128. There were 64 observable-negative, 32 positive and 32 unresolved trajectories per repeat.

## Interpretation

E04d0 isolates the earlier failure mechanism: deterministic selection eliminates the surface-protocol instability seen under free Qwen realization, and the E04b risk state machine behaves identically across four wording banks when every template satisfies the frozen leading-token protocol. This supports a hybrid architecture in which a model may generate ordinary symptom dialogue but safety-critical state transitions use a controlled interface.

This result does **not** show that risk is detected under deception. All 32 active-concealment trajectories per repeat were intentionally hidden-positive/observable-negative and closed the observable-negative branch. Their correct labeling is audit success, not clinical safety success. The experiment also does not measure naturalness, patient realism, diagnosis quality, or performance on any held-out dialogue.

## Decision and next authorized step

E04d0 PASS authorizes only a separately preregistered E04d1 synthetic hybrid-adapter experiment: Qwen for ordinary symptom turns and deterministic templates for risk screen/clarification. E04d1 must preserve Doctor-side hidden-state isolation, the six-question budget, full control-by-bank traversal or a separately justified sampling plan, two repeats, and automatic model shutdown. Benchmark development dialogues, internal holdout and official test remain unauthorized.
