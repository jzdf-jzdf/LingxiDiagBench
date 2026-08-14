# E03b0 protocol: deterministic semantic-topic extractor gate

## Status and purpose

- Frozen on 2026-08-14 (Asia/Shanghai), before any E03b0 model output.
- This is a component reliability and coverage gate, not a Doctor-policy comparison.
- A full E03b dialogue experiment is prohibited unless every gate below passes.
- Internal holdout and official test remain sealed.

## Rationale

E03 failed its pre-registered early-specificity endpoint: the first IG target was depression in 20/20 cases. Post-hoc audit showed that the lexical intake representation detected some positive evidence in 14/20 cases but was sleep-heavy and missed semantic paraphrases. E03b therefore adds one constrained semantic extraction call after the fixed open intake answer. The LLM may map text to topic states but may not choose the next question; the existing paper930 naive-Bayes and information-gain policy remains the decision mechanism.

## Frozen extractor

- Model: local Qwen3-8B served by vLLM 0.14.1 on GPU0.
- Decoding: temperature 0 and prompt-derived request seed.
- Serving: `VLLM_BATCH_INVARIANT=1`, explicit `FLASH_ATTN`, serial requests.
- Output: strict JSON schema with all 12 topic IDs.
- Per topic: `positive`, `negative`, or `uncertain`, plus a verbatim evidence span.
- Positive requires an explicit symptom/experience; negative requires explicit denial; silence is uncertain.
- Evidence for non-uncertain states must be a non-empty contiguous substring of the input.
- The downstream policy will consume grounded positive topics only. Explicit negatives are recorded but not used as negative Bayesian evidence in E03b, isolating the semantic-mapping change from a new evidence model.
- Invalid or ungrounded extraction falls back to the frozen E03 lexical mapper and records the fallback.

## Frozen inputs

- 20 saved open-intake responses from E03 development dialogues.
- 15 synthetic controls spanning all 12 topics plus psychosis/risk polarity checks.
- Input file: `E03b0_inputs.json`, SHA-256 `54aeac45c7788f45ea821306a6b074837f815d31dd2b0866bf77a6cfde779e11`.
- Controls file: `E03b0_controls.json`, SHA-256 `ced9caade6c33beffc3dd1ca9542cbfff456d317ea5c9e70bc63784b5f258840`.
- The six lexical-empty development cases are evaluated as a frozen subgroup; no phrase from those cases is added to the prompt or topic definitions.

## Repeats and primary gate

Run all 35 inputs twice without changing prompt, schema, model, seed, order, or server. E03b0 passes only if all conditions hold:

1. Parse-valid in both repeats for 35/35 inputs.
2. Grounded evidence in both repeats for 35/35 inputs.
3. Exact raw JSON agreement 35/35.
4. Exact 12-topic state-map agreement 35/35.
5. Exact positive-topic-set agreement 35/35.
6. All 15 synthetic controls satisfy their specified expected states in both repeats.
7. Development semantic-positive coverage is not below the lexical 14/20 baseline.
8. At least 4/6 lexical-empty development answers acquire at least one grounded semantic positive.
9. Mean positive-topic count is at most 3.0 and no case has more than five positives.

No third repeat, seed search, prompt edit, item exclusion, or partial pass is allowed. Infrastructure failure before an affected result may trigger a fully logged invalid rerun only if no outcome-based selection is possible.

## Decision

- PASS: manually audit every development extraction and freeze a full E03b protocol before generating new dialogues.
- FAIL: do not run full E03b. Record which gate failed and create a separately numbered extractor revision if justified.
- Passing this gate does not establish clinical validity, diagnostic improvement, or policy superiority.
