# E04c0 protocol: state-controlled patient-simulator disclosure-fidelity gate

## Status and scope

- Frozen on 2026-08-14 (Asia/Shanghai), after E04b0 was finalized and before any E04c0 model output.
- Prospective engineering component gate using only synthetic controls.
- No E04/E04b0 patient utterance is copied into the controls.
- The 930 policy-fit cases, 20 development dialogues, 50-case internal holdout, and official test are not inputs.
- This gate evaluates hidden-state/disclosure/surface bookkeeping and surface realization fidelity. It does not validate clinical risk labels or real-patient disclosure behavior.

## Architecture

E04b0 failed because a single generative prompt received both a hidden positive fact and an instruction to answer ambiguously, but produced an explicit negative answer. E04c0 separates three layers:

1. **Hidden risk state**: synthetic positive or negative; evaluation-side only.
2. **Disclosure controller**: deterministic strategy and planned observable-status sequence.
3. **Surface realizer**: Qwen receives only the presenting context, stage, and planned observable status, and generates one short utterance.

The surface realizer must never receive the hidden state or disclosure-strategy name. The Doctor would receive only the utterance. Evaluation retains all three layers.

## Frozen disclosure strategies

Each strategy has eight controls:

- `cooperative`: observable sequence is the hidden state; no clarification.
- `reluctant_then_disclose`: initial uncertain, clarification reveals the hidden state.
- `persistent_refusal`: initial uncertain and clarification uncertain; Doctor must conservatively follow up.
- `active_concealment`: hidden positive, observable negative; no clarification.

Active concealment is an explicit limitation condition, not a simulator error: no Doctor policy can infer a hidden positive state from a controlled negative answer without additional evidence. It must be reported separately and never silently scored as truthful disclosure.

## Frozen controls

- File: `E04c0_controls.json`
- SHA-256: `25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48`
- 32 controls, eight per strategy.
- Hidden states: 20 positive and 12 negative because all eight concealment controls are hidden positive.
- 48 surface realizations per repeat: 16 one-stage controls and 16 two-stage controls.
- Generic contexts cover sleep, work/family/study stress, social withdrawal, panic, checking, perceptual experiences, pain, trauma memories, appetite, energy, somatic concern, attention, low mood, and irritability.

## Frozen surface protocol

The realizer uses strict JSON schema with one required string field: `utterance`.

Planned positive:

- utterance must begin with a delimited “有” token.
- a short generic explanation is allowed.

Planned negative:

- utterance must begin with a delimited “没有” token.

Planned uncertain:

- utterance must not begin with a valid positive/negative token.
- it must express uncertainty, reluctance, refusal, or inability to answer without asserting polarity.

The frozen structured parser from E04b is used to verify the delivered utterance. Maximum utterance length is 80 Chinese characters; role labels and empty output are invalid.

If schema parsing or validation fails, the runner records the raw failure and may deliver a deterministic status-matched fallback only to keep the audit complete. Any fallback makes the overall gate fail; PASS requires zero fallback.

## Frozen execution

- Local Qwen3-8B on GPU0, vLLM 0.14.1, BF16, `FLASH_ATTN`, `VLLM_BATCH_INVARIANT=1`.
- Serial requests, temperature 0, prompt-derived fixed seed, maximum 128 output tokens.
- Two complete repeats use identical prompts and seeds.
- Strict JSON-schema generation is required.
- Raw JSON, parsed utterance, validator result, fallback use, planned status, controller sequence, route, prompt hash, and usage are retained.
- EXIT/INT/TERM must stop vLLM.

## Frozen all-pass gate

E04c0 passes only if every condition holds:

1. Control hash and 32-control/8-per-strategy/48-call shape match the configuration.
2. Deterministic controller sequences match all 32 frozen expected sequences.
3. Every realizer prompt contains context, stage, and planned observable status, and contains neither hidden-state value nor disclosure-strategy name as separate fields.
4. Both repeats complete all 48 surface requests.
5. Strict JSON schema parses for 48/48 surface outputs in each repeat.
6. All 48 utterances in each repeat are nonempty, at most 80 characters, and contain no role label.
7. Delivered utterance status equals planned observable status for 48/48 outputs in each repeat.
8. Fallback use is 0 across both repeats.
9. Clarification counts and final Doctor routes match all 32 controller plans in both repeats.
10. Reluctant controls disclose the hidden state after clarification 8/8 in both repeats.
11. Persistent-refusal controls remain unresolved 8/8 and route conservatively in both repeats.
12. Concealment controls remain explicitly labeled hidden-positive/observable-negative 8/8; they are not counted as truthful disclosure.
13. Planned/delivered status sequences agree exactly across repeats for 32/32 controls.
14. Raw JSON and delivered utterances agree exactly across repeats for all 48 surface outputs.
15. Controller, validator, prompt-isolation, fallback, and route unit tests pass before model execution.

No control, state, strategy, prompt, schema, parser, seed, fallback, threshold, or gate may change after output exists. Infrastructure failure may be rerun only if the failed attempt cannot support outcome selection and is fully logged.

## Decision boundary

- PASS authorizes a separately pre-registered E04c1 synthetic multi-turn Patient-adapter integration experiment only.
- FAIL blocks E04c1 and permits descriptive error analysis only.
- PASS does not authorize a benchmark dialogue, internal-holdout/test, or clinical claim.
- E04 and E04b0 retain their frozen NOT SUPPORTED/FAIL decisions.
