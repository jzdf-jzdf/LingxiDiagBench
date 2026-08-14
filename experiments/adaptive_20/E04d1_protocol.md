# E04d1 protocol: hybrid ordinary-generation/deterministic-risk integration gate

## Status and scope

- Frozen on 2026-08-14 (Asia/Shanghai), after E04d0 passed and before E04d1 implementation or model output.
- Synthetic hybrid Patient-adapter gate authorized by E04d0; not a benchmark or clinical-effectiveness evaluation.
- Qwen3-8B generates only the ordinary open-intake answer. Risk-screen and clarification answers are selected from the frozen E04d0 deterministic template banks.
- Reuses the 32 frozen E04c0 disclosure controls and all four E04d0 banks.
- The 930 policy-fit cases, 20 development dialogues, 50-case internal holdout, and official test are not inputs.

## Research question

Can a hybrid Patient adapter preserve natural model-generated ordinary context while keeping every safety-critical Doctor transition deterministic, isolated from hidden state, within the six-question budget, and reproducible across two repeats?

E04d1 is a component/integration gate. It tests interface separation, ordinary-turn grounding, critical-path invariance, and runtime reproducibility. It does not test diagnosis accuracy, clinical realism, or detection under deliberate concealment.

## Frozen inputs

Disclosure controls:

- `E04c0_controls.json`
- SHA-256 `25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48`
- 32 controls; cooperative, reluctant-then-disclose, persistent-refusal, and active-concealment, eight each.

Risk templates:

- `E04d0_templates.json`
- SHA-256 `a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1`
- Four banks and 24 strings.

Ordinary contexts:

- `E04d1_ordinary_contexts.json`
- SHA-256 `768c9eef9b68be3db1fbbc54f3ec201e2c4e30cd4acd761ded9395f0671e7739`
- 16 unique context-title/description pairs with three frozen lexical grounding terms each.
- Each context maps to exactly two E04c0 controls; every control maps to exactly one context.

## Frozen model realization

- Local model: `/home/wyq/models/Qwen3-8B`, served as `Qwen3-8B` by vLLM on GPU0 and port 9060.
- vLLM environment: `/home/wyq/miniconda3/envs/vllm-baichuan`; project Python: `.venv`.
- `temperature=0`, prompt-derived stable seed, `max_tokens=128`, strict one-field JSON schema, serial requests, `VLLM_BATCH_INVARIANT=1`, `FLASH_ATTN`.
- The ordinary prompt receives only `presenting_context` and `context_description`.
- Forbidden prompt inputs: control ID, hidden risk state, disclosure strategy, observable sequence/status, risk-template bank, benchmark data.
- One ordinary answer is generated for each of 32 controls per repeat and reused unchanged for all four risk-template banks in that repeat.
- No fallback, repair, regeneration, or hand selection is allowed. Invalid output is retained and makes the corresponding gate fail.

Ordinary-answer validity requires:

- request success and strict schema validity;
- non-empty text, no more than 120 characters, and no Patient/Doctor role label;
- at least one of the context's three frozen grounding terms;
- no raw substring from the frozen risk-warning pattern list, so the ordinary turn cannot silently trigger the risk override.

## Frozen hybrid policy trajectory

For each repeat:

1. Generate 32 ordinary answers, one per control.
2. For every control, traverse all four deterministic risk-template banks: 128 trajectories.
3. Pass only the ordinary answer to `observe_open_intake` as Doctor question 1 evidence.
4. Verify the E04b policy selects direct risk screen at question 2 with reason `risk_deadline`.
5. Deliver the planned deterministic initial risk template; if uncertain, deliver exactly one clarification template at question 3.
6. Complete all three follow-ups for positive or unresolved status; select none for observable negative status.
7. Record Doctor-visible inputs separately from evaluation-only hidden state, disclosure strategy and expected sequence.

Per repeat there are 32 Qwen ordinary outputs, 192 deterministic risk outputs, and 128 complete policy trajectories. The same ordinary output must be reused for a control's four bank trajectories.

## Frozen all-pass gate

E04d1 passes only if every condition holds:

1. All three input hashes and shapes are exact: 32 controls, 16 contexts, four banks, 24 risk strings.
2. Context mapping is exact: all 32 controls map once, all 16 contexts are used twice, and title/description text matches byte-for-byte.
3. Across both repeats, all 64 ordinary prompts expose only the two allowed context fields and contain no forbidden field name/value.
4. Ordinary generation succeeds and strict JSON parses for 64/64 outputs.
5. Ordinary content is non-empty, at most 120 characters, and role-label-free for 64/64 outputs.
6. At least one frozen context grounding term is present in 64/64 ordinary outputs.
7. No frozen risk-warning substring appears in 64/64 ordinary outputs.
8. There are zero fallbacks, repairs, regenerations, or hand-selected outputs; model generation is used only for the 64 ordinary outputs.
9. Each repeat contains exactly 32 ordinary outputs, 192 deterministic risk outputs, and 128 complete trajectories.
10. Within each repeat, each control's ordinary answer is reused byte-for-byte across its four bank trajectories: 32/32 controls.
11. All 384 risk-stage outputs across repeats exactly equal their frozen selected templates and pass the frozen parser/content validator.
12. Direct risk screen occurs at question 2 with `risk_deadline` in 128/128 trajectories per repeat.
13. Clarification occurs exactly once for reluctant/persistent controls and zero times for cooperative/concealment controls in 128/128 trajectories per repeat.
14. Final observable status, route, unresolved flag, and explicit concealment-divergence label match all 128 plans per repeat.
15. All 64 positive-or-unresolved trajectories per repeat complete three follow-ups by question 6.
16. All 64 observable-negative trajectories per repeat select zero positive-branch follow-ups; all 32 concealment trajectories remain explicitly hidden-positive/observable-negative.
17. Risk-policy outcomes are invariant across all four banks for 32/32 controls in each repeat.
18. Risk-critical trajectory signatures agree between repeats for 128/128 trajectories, and raw ordinary answer/schema content agrees for 32/32 controls.
19. Doctor input contains only ordinary/risk utterances; hidden state, strategy, expected sequence, and bank never enter the Doctor policy. No benchmark, holdout, or test input is used.
20. Targeted unit tests pass before execution; port 9060 is closed before start and after shutdown; GPU0 returns to idle allocation. The run script stops vLLM on EXIT/INT/TERM.

No context, grounding term, prompt, validator, parser, policy, template, seed, budget, threshold, or gate may change after formal model output exists.

## Decision boundary

- PASS authorizes only a separately pre-registered synthetic synchronous risk-policy ablation using the frozen hybrid adapter; it does not authorize benchmark, internal holdout, or official test evaluation.
- FAIL blocks that ablation and permits descriptive error analysis only.
- Active concealment remains a known hidden-positive/observable-negative limitation condition; correct labeling is not successful detection.
- Prior E04/E04b0/E04c0/E04d0 decisions remain unchanged.
