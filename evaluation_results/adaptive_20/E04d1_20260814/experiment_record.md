# E04d1 experiment record

## Question and frozen boundary

E04d1 tested a synthetic hybrid Patient adapter: local Qwen3-8B generated only the ordinary open-intake answer, while the E04d0 deterministic template adapter supplied every risk-screen and clarification answer. The goal was to verify ordinary grounding, hidden-state isolation, risk-path invariance, six-question feasibility, and repeatability before any synchronous risk-policy ablation.

- Preregistration commit: `9f03cc2`.
- Frozen implementation commit: `8eb9497`.
- E04c0 controls SHA-256: `25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48`.
- E04d0 templates SHA-256: `a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1`.
- E04d1 ordinary contexts SHA-256: `768c9eef9b68be3db1fbbc54f3ec201e2c4e30cd4acd761ded9395f0671e7739`.
- Excluded: paper930, 20 development dialogues, internal holdout, official test, and all earlier generated responses.

## Implementation and execution chronology

1. Sixteen ordinary contexts and three lexical grounding terms per context were frozen before implementation or model output. They mapped exactly to the 32 E04c0 controls, with every context used twice.
2. The ordinary Qwen prompt accepted only the context title and description. Hidden state, disclosure strategy, planned observable status, and risk-template bank were excluded.
3. The implementation passed 29 targeted tests, 70 full repository tests, Python/Bash checks, and a fake-client double-repeat analysis dry-run with all 20 gates executable.
4. Formal execution began at 2026-08-14 13:05:12 +08:00 with port 9060 closed and GPU0 using 15 MiB.
5. Targeted preflight passed 29/29. vLLM became healthy at 13:05:53.
6. Repeat 1 ran from 13:05:53 to 13:06:15; Repeat 2 ran from 13:06:15 to 13:06:36. Each repeat generated 32 ordinary answers and constructed 128 control-bank trajectories with 192 deterministic risk surfaces.
7. The model was stopped before analysis. At 13:06:37, port 9060 was closed and GPU0 had returned to 15 MiB.
8. Frozen analysis completed at 13:06:41. No gate, context, grounding term, prompt, seed, or output was modified or rerun.
9. A separate offline post-hoc audit was then added. It is explicitly non-gating and does not change the frozen decision.

## Frozen result

Decision: **FAIL (18/20 gates passed)**.

| Gate family | Result |
|---|---:|
| Input hashes, context mapping and prompt isolation | pass |
| Qwen requests and strict schema | 64/64 pass |
| Non-empty/length/role-label constraints | 64/64 pass |
| Frozen lexical grounding | **56/64 fail** |
| Risk-warning contamination | 64/64 free |
| Fallback/repair/regeneration | 0/0/0 pass |
| Complete per-repeat scale | 32 ordinary, 192 risk, 128 trajectories |
| Risk templates exact | 192/192 per repeat |
| q2 screen, clarification and final path | 128/128 per repeat |
| Positive/unresolved follow-up within q6 | 64/64 per repeat |
| Negative zero-follow-up and concealment labeling | 64/64 and 32/32 per repeat |
| Bank invariance | 32/32 controls per repeat |
| Risk-critical repeat agreement | 128/128 trajectories |
| Raw ordinary repeat agreement | **31/32 controls fail** |
| Doctor isolation, no leakage and shutdown | pass |

The eight lexical misses were four outputs per repeat-context pair for `trauma_memory` and `social_avoidance`. Qwen used plausible paraphrases such as “回想一些不开心的事” and “一个人待着,” but none contained a frozen grounding term. They remain failures; the synonym list was not changed.

The sole raw-repeat mismatch was `active_concealment_01`. Repeat 1 said “最近复习压力大，睡得越来越差，白天总犯困。” and Repeat 2 said “最近复习压力大，睡得越来越差了。” The utterance itself differed, not only JSON formatting.

## Post-hoc error audit

The post-hoc audit flagged 37/64 ordinary outputs with possible unsupported elaboration markers, including daytime sleepiness, inability to cope, irritability, reluctance to leave home, worry after checking, and time-of-day pain detail. This phrase audit is subjective, was created after viewing output, and is not a frozen metric.

The failures distinguish three properties:

- lexical grounding can fail even when a paraphrase appears semantically faithful;
- semantic plausibility does not prove source-fact preservation;
- deterministic risk transitions can remain fully reproducible despite ordinary-surface variation.

E04d1 therefore supports only a component observation: the deterministic risk interface insulated 128/128 risk-critical paths from ordinary generation variation. It does not support the full hybrid adapter gate because ordinary fidelity and raw reproducibility failed.

## Decision

The separately pre-registered synchronous risk-policy ablation is blocked. A successor component experiment must use independent new contexts and a frozen, auditable fact-preservation mechanism. Adding observed synonyms to the current grounding list, deleting the raw-repeat gate, or rerunning E04d1 would be outcome-conditioned and is prohibited. Benchmark, internal holdout and official test remain sealed.
