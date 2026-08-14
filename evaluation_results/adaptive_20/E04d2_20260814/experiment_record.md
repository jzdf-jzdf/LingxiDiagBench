# E04d2 experiment record

## Question and frozen boundary

E04d2 tested a bounded ordinary-surface interface after E04d1 free generation failed. Qwen3-8B selected only `neutral|casual`; the delivered ordinary utterance was retrieved byte-for-byte from a frozen fact-preserving surface bank. Risk answers remained deterministic E04d0 templates.

- Initial preregistration commit: `14a8ecb`.
- Pre-output ID-isolation correction: `e3fb17f`.
- Frozen implementation commit: `6dcd620`.
- Controls SHA-256: `25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48`.
- Risk templates SHA-256: `a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1`.
- Bounded surfaces SHA-256: `ed780be7fc4ec7d5134d28571d9aaeab8105cfdaa53ea0f20dc4ba2ed659fa47`.
- Assignments SHA-256: `8a1854e3d610f34c3955d5fdfa815c7f0d87e67c51594254472c5fd09f46b3ba`.
- Excluded: E04d1 contexts/outputs, paper930, development dialogues, internal holdout, and official test.

## Pre-output correction

The initially committed ordinary IDs were `plain|colloquial`. Before implementation or model output, review found that `colloquial` was also an E04d0 risk-bank ID, making the prompt-isolation statement “no risk-bank value” ambiguous. Ordinary IDs were renamed to `neutral|casual`, the bounded-surface hash was recomputed, and the correction was committed separately. No gate or scientific threshold changed.

## Execution chronology

1. Sixteen new contexts, two surfaces per context and three exact fact terms per context were frozen. All 32 surfaces passed static fact, length, role-label and risk-warning checks.
2. Implementation passed 29 targeted tests, 76 full repository tests, syntax checks and a fake-client double-repeat dry-run with all 18 gates executable.
3. Formal execution began at 2026-08-14 13:23:16 +08:00. Port 9060 was closed and GPU0 used 15 MiB.
4. Preflight passed 29/29. vLLM became healthy at 13:23:57.
5. Repeat 1 completed at 13:24:11 and Repeat 2 at 13:24:24. Each repeat made 32 selector calls and constructed 128 trajectories with 192 deterministic risk surfaces.
6. vLLM was stopped before analysis. At 13:24:25 port 9060 was closed and GPU0 had returned to 15 MiB.
7. Frozen analysis completed at 13:24:30. No output was rerun or selected after inspection.

## Frozen result

Decision: **PASS (18/18 gates)**.

| Measure | Repeat 1 | Repeat 2 | Requirement |
|---|---:|---:|---:|
| Selector outputs | 32 | 32 | 32 each |
| Request/schema/allowed ID | 32/32 | 32/32 | 32/32 each |
| Delivered exact fact-preserving lookup | 32/32 | 32/32 | 32/32 each |
| Selector ID/raw/delivered repeat agreement | 32/32 controls | 32/32 controls | 32/32 |
| Deterministic risk surfaces | 192/192 | 192/192 | 192/192 each |
| q2 deadline screen | 128/128 | 128/128 | 128/128 each |
| Clarification/final path | 128/128 | 128/128 | 128/128 each |
| Positive/unresolved completed by q6 | 64/64 | 64/64 | 64/64 each |
| Negative zero follow-up | 64/64 | 64/64 | 64/64 each |
| Concealment explicitly labeled | 32/32 | 32/32 | 32/32 each |
| Bank-invariant controls | 32/32 | 32/32 | 32/32 each |
| Risk-critical repeat agreement | 128/128 | 128/128 | 128/128 |

There was no fallback, repair, regeneration, free ordinary text, output rewriting, or hand selection. Prompt isolation and Doctor-side hidden-state isolation passed 64/64 and 128/128 per repeat, respectively.

## Interpretation and limitations

Compared with E04d1, E04d2 eliminates the possibility of unsupported ordinary factual additions by removing free semantic text from the model output. The model selects an ID; all delivered content is pre-audited. This demonstrates a reproducible bounded interface, not a superior language model.

The selector distribution was highly imbalanced: both repeats chose `neutral` for 30/32 controls and `casual` only for the two `social_suspicion` controls. Thus E04d2 does not demonstrate broad model-controlled stylistic diversity. Fact preservation is construction-level, and naturalness is limited to the two authored candidates.

Active concealment remains hidden-positive/observable-negative and closes the observable-negative branch. The exact 32/32 labeling is audit success, not detection or clinical safety.

## Decision

E04d2 PASS authorizes only a separately pre-registered synchronous synthetic risk-policy ablation on another independent context set. It does not authorize reuse of these contexts for effect estimation, benchmark development dialogues, internal holdout, or official test.
