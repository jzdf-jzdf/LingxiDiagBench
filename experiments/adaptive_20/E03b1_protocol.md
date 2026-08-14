# E03b1 protocol: constrained semantic-topic extractor revision

## Status and purpose

- Frozen on 2026-08-14 (Asia/Shanghai), before any E03b1 model output.
- Separately numbered revision after E03b0 failed its grounding, raw-output repeatability, and over-label gates.
- This is a component gate, not a Doctor-policy comparison. Full E03b dialogues remain prohibited unless all E03b1 gating checks pass and the 20 development outputs are manually audited.
- Internal holdout and official test remain sealed.

## One allowed revision

The inputs, order, model, temperature, request-seed rule, schema, and serving configuration are unchanged from E03b0. E03b1 changes only the extractor instructions and adds deterministic post-parse normalization:

1. Unmentioned topics must be `uncertain`, never `negative`.
2. Evidence must be the shortest sufficient contiguous source span.
3. Only the current help-seeking subject is labeled; symptoms of relatives/background people are excluded.
4. Depression, trauma, child-behavior, function, and other topic boundaries are stated narrowly.
5. At most five positive topics may be emitted.
6. Any non-uncertain raw state lacking valid source evidence is canonicalized to uncertain and logged. Downstream logic consumes canonical grounded positives only.

The normalization is a safety boundary, not permission for the model to violate grounding: the gate still requires 35/35 raw outputs grounded in both repeats and therefore zero canonicalizations.

## Frozen inputs and execution

- Exact E03b0 frozen input file: `E03b0_inputs.json`, SHA-256 `54aeac45c7788f45ea821306a6b074837f815d31dd2b0866bf77a6cfde779e11`.
- 20 saved E03 development responses and 15 synthetic controls, fixed order.
- Local Qwen3-8B on GPU0, vLLM 0.14.1, temperature 0, prompt-derived seed, serial requests.
- `VLLM_BATCH_INVARIANT=1`, explicit `FLASH_ATTN`, two repeats only.
- No phrase from a development response is inserted into the topic boundaries.

## Frozen gate

E03b1 passes only if every gating condition holds:

1. Parse-valid in both repeats for 35/35 inputs.
2. Raw evidence fully grounded for 35/35 in both repeats.
3. Every consumed canonical positive grounded for 35/35 in both repeats.
4. Exact raw 12-topic state-map agreement 35/35.
5. Exact canonical 12-topic state-map agreement 35/35.
6. Exact canonical positive-topic-set agreement 35/35.
7. Zero canonicalizations across both repeats.
8. All 15 controls satisfy their specified canonical states in both repeats.
9. Development semantic-positive coverage is at least the frozen lexical 14/20.
10. At least 4/6 frozen lexical-empty cases acquire a grounded semantic positive.
11. Mean development positive count is at most 3.0 and no case exceeds five.

Exact raw JSON equality is reported as a secondary, non-gating repeatability measure. This choice is frozen before outputs because the raw evidence string is retained only for audit and is never consumed downstream; the raw state map, canonical state map, and positive set remain exact-agreement gates.

No third repeat, seed search, prompt edit, item exclusion, threshold edit, or partial pass is allowed. Infrastructure failure may trigger a logged rerun only before outcome-based selection is possible.

## Decision

- PASS: manually audit all 20 development extractions. Full dialogues require that separate audit plus a newly frozen protocol.
- FAIL: full E03b remains blocked; record the failure without tuning on holdout/test.
- PASS does not establish clinical validity, diagnostic benefit, or policy superiority.
