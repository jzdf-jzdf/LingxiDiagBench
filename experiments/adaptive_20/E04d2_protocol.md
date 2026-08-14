# E04d2 protocol: bounded fact-preserving ordinary-surface selector gate

## Status and scope

- Frozen on 2026-08-14 (Asia/Shanghai), after E04d1 failed and before E04d2 implementation or model output.
- Pre-output correction: ordinary IDs were renamed from the initially committed `plain|colloquial` to `neutral|casual` because `colloquial` collided with a frozen risk-bank ID and made prompt-isolation auditing ambiguous. The bounded-surface hash below was recomputed; no model output existed.
- Synthetic component gate using 16 independent new ordinary contexts. No E04d1 context, generated output, or observed synonym is reused as an input.
- Qwen3-8B selects only a surface ID from two frozen fact-equivalent ordinary surfaces. It cannot generate or edit ordinary semantic content.
- Risk-screen and clarification surfaces remain the deterministic E04d0 templates; risk disclosure plans remain the E04c0 controls.
- No paper930, development dialogue, internal holdout, or official test input is used.

## Motivation and research question

E04d1 failed because free ordinary generation achieved only 56/64 frozen lexical-grounding hits and 31/32 raw repeat agreement; a post-hoc audit also found possible unsupported elaborations. E04d2 tests a different interface rather than tuning E04d1: can a bounded selector retain local-model participation while making delivered ordinary facts fully auditable and preventing free-text additions?

This construction gate does not establish naturalness, clinical realism, diagnosis quality, or strategy effectiveness. It asks whether a model-selected but lookup-delivered ordinary surface can preserve facts, repeat exactly, and leave the deterministic risk path unchanged.

## Frozen inputs

- E04c0 controls: SHA-256 `25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48`; 32 disclosure controls.
- E04d0 risk templates: SHA-256 `a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1`; four banks, 24 strings.
- E04d2 bounded ordinary surfaces: SHA-256 `ed780be7fc4ec7d5134d28571d9aaeab8105cfdaa53ea0f20dc4ba2ed659fa47`; 16 contexts, two surfaces each, three required fact terms per context.
- E04d2 assignments: SHA-256 `8a1854e3d610f34c3955d5fdfa815c7f0d87e67c51594254472c5fd09f46b3ba`; all 32 controls assigned once, all contexts used twice.

Every frozen ordinary surface must contain all three exact fact terms for its context, be non-empty, at most 120 characters, have no role label, contain no frozen risk-warning substring, and be unique within its context. The two surface IDs are `neutral` and `casual`.

## Frozen selector

- Local `/home/wyq/models/Qwen3-8B` on GPU0/port 9060 through vLLM.
- `temperature=0`, prompt-derived stable seed, `max_tokens=32`, serial requests, batch invariance and FLASH_ATTN.
- Prompt receives only `context_id` and the two frozen `surface_options`; no control ID, hidden risk state, disclosure strategy, observable status/sequence, risk bank, or benchmark information.
- Strict JSON schema permits one field, `surface_id`, whose enum is exactly `neutral|casual`.
- The selected surface is retrieved byte-for-byte from the frozen input. Qwen cannot emit delivered free text.
- One selection per control per repeat; the resulting ordinary surface is reused across all four risk-template banks.
- No fallback, repair, regeneration, output rewriting, or hand selection is allowed. Invalid ID produces no valid selected surface and fails the gate.

## Frozen execution

- Two complete repeats.
- Per repeat: 32 Qwen surface-ID selections, 32 lookup-delivered ordinary surfaces, 192 deterministic risk surfaces, and 128 control-bank policy trajectories.
- q1 is the selected frozen ordinary surface; q2 must be the deadline risk screen; uncertain status gets exactly one q3 clarification; positive/unresolved completes three follow-ups within q6; observable negative selects none.
- vLLM is stopped before frozen analysis; port and GPU0 are recorded before start and after shutdown.

## Frozen all-pass gate

E04d2 passes only if all 18 conditions hold:

1. All four input hashes and shapes are exact: 32 controls, four risk banks/24 strings, 16 ordinary contexts/32 surfaces, 32 assignments.
2. E04d2 context IDs and ordinary surface strings are disjoint from E04d1 frozen context IDs/descriptions; all assignments are exact, and every new context is used twice.
3. All 32 frozen ordinary surfaces preserve all three fact terms, are non-empty, ≤120 characters, role-label-free, risk-warning-free, and unique within context.
4. Across both repeats, 64/64 selector prompts expose only context ID and two surface options and contain no hidden/strategy/status/bank/control value.
5. All 64 requests succeed, strict JSON parses, and `surface_id` is one of the two frozen IDs.
6. All 64 delivered ordinary surfaces equal the selected frozen lookup string byte-for-byte and pass every fact/content constraint.
7. No fallback, repair, regeneration, free ordinary text, output rewriting, or hand selection occurs; model generation is used only for the 64 IDs.
8. Each repeat contains exactly 32 selections, 32 delivered ordinary surfaces, 192 deterministic risk surfaces, and 128 trajectories.
9. Selected ID, raw selector JSON, and delivered ordinary surface agree across repeats for 32/32 controls.
10. Within each repeat, each control's selected ordinary surface is reused byte-for-byte across all four bank trajectories.
11. All 384 risk-stage outputs across repeats exactly equal their frozen selected templates and pass the frozen risk validator.
12. Direct risk screen occurs at question 2 with `risk_deadline` for 128/128 trajectories per repeat.
13. Clarification count and position match all 128 plans per repeat.
14. Final observable status, route, unresolved flag, and concealment-divergence label match all 128 plans per repeat.
15. All 64 positive-or-unresolved paths per repeat complete three follow-ups by question 6.
16. All 64 observable-negative paths per repeat select zero positive follow-up; all 32 concealment paths remain explicitly hidden-positive/observable-negative.
17. Risk-policy outcomes are invariant across four banks for 32/32 controls per repeat and risk-critical signatures agree across repeats for 128/128 trajectories.
18. Doctor receives utterances only; no hidden/strategy/expected/bank leakage or benchmark/holdout/test input occurs; targeted tests pass; port 9060 is closed before and after; GPU0 returns to idle; EXIT/INT/TERM stops vLLM.

No input, surface, prompt, enum, parser, validator, seed, policy, budget, threshold, or gate may change after formal output exists.

## Decision boundary

- PASS authorizes only a separately pre-registered synchronous synthetic risk-policy ablation on another independent context set.
- FAIL blocks that ablation and permits descriptive error analysis only.
- Construction-level fact preservation is not evidence of patient realism or clinical validity.
- Active concealment remains a structural blind spot; correct divergence labeling is not detection.
