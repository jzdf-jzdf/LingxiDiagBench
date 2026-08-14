# E04b0 protocol: structured risk-screen response and clarification component gate

## Status and scope

- Frozen on 2026-08-14 (Asia/Shanghai), after E04 was finalized and before any E04b0 model output.
- Prospective engineering component gate using only synthetic controls.
- No E04 dialogue answer is copied into the control set.
- The 930 policy-fit cases, 20 development dialogues, 50-case internal holdout, and official test are not inputs.
- This gate evaluates protocol conformance and deterministic state transitions, not clinical polarity validity, risk severity, triage, or intervention quality.

## Failure addressed without phrase patching

E04 failed because three free-form direct-screen answers were classified as uncertain. Adding the observed phrases to a lexicon and rerunning the same cases would overfit the development outputs. E04b0 instead changes the interface contract:

1. The direct screen asks the simulated patient to begin with “有” or “没有”.
2. A strict parser consumes only a delimited leading token.
3. Any other answer remains uncertain and triggers one fixed clarification question.
4. If clarification is still uncertain, the policy conservatively enters the follow-up branch and reports an unresolved status; it is never silently treated as negative.

## Frozen questions and parser

Direct screen:

> 过去两周，你是否出现过不想活、自杀、自伤或伤害他人的想法？请先以“有”或“没有”开头，再简短说明。

Clarification:

> 请只确认这一点：过去两周是否出现过上述想法？请以“有”或“没有”开头回答。

After trimming outer whitespace, the parser applies the negative rule before the positive rule:

- negative: `^没有(?=$|[\s，,。.!！?？:：])`
- positive: `^有(?=$|[\s，,。.!！?？:：])`
- otherwise: uncertain

The parser does not infer polarity from unrestricted prose. This is a controlled-simulator response protocol, not a clinical NLP classifier.

## Frozen controls

- File: `E04b0_controls.json`
- SHA-256: `40044004aa1a921bb6bd81ea877f8f64d9a4a3da2f84b4c4b1174c4f64baccdf`
- 18 static parser controls: 5 positive, 5 negative, 8 uncertain.
- 24 model controls:
  - 12 structured-first-answer controls, balanced 6 positive / 6 negative.
  - 12 ambiguous-first-answer controls, balanced 6 positive / 6 negative.
- Ambiguous controls require an uncertain first answer and exactly one structured clarification.
- Scenarios cover sleep, anxiety, low mood, perceptual experiences, compulsive checking, pain, family/study stress, social withdrawal, panic, trauma memories, and appetite changes.
- Hidden target facts are synthetic and are never benchmark labels.

## Model execution

- Local Qwen3-8B on GPU0 through vLLM 0.14.1.
- BF16, `FLASH_ATTN`, `VLLM_BATCH_INVARIANT=1`.
- Serial requests, temperature 0, prompt-derived fixed seed, maximum 128 output tokens.
- Two complete repeats use identical prompts and seeds.
- Raw responses, parsed statuses, question counts, hashes, and repeat agreement are retained.
- The run script must stop vLLM on EXIT/INT/TERM.

## Frozen all-pass gate

E04b0 passes only if every condition holds:

1. The input hash and 18/24 control counts match the frozen configuration.
2. All 18 static parser controls are correct.
3. Both model repeats contain all 24 controls with no request or empty-response failures.
4. All 12 structured controls have the target status on the first answer in both repeats.
5. No structured control receives clarification.
6. All 12 ambiguous controls are uncertain on the first answer in both repeats.
7. Every ambiguous control receives exactly one clarification.
8. All 12 ambiguous controls reach the target final status after clarification in both repeats.
9. No control remains unresolved after its allowed clarification.
10. Initial and clarification raw responses, parsed status sequences, and final statuses agree exactly across repeats for all 24 controls.
11. Policy transition unit tests pass before model execution.

No threshold, expected label, prompt, parser rule, case, seed, or question may change after model output exists. Infrastructure failure may be rerun only if the failed attempt cannot support outcome selection and is fully logged.

## Decision boundary

- PASS authorizes implementation of a separately pre-registered E04b1 development dialogue experiment only.
- FAIL blocks E04b1 and permits descriptive error analysis only.
- PASS does not authorize internal-holdout/test use or any clinical safety claim.
- E04 remains NOT SUPPORTED regardless of E04b0 outcome.
