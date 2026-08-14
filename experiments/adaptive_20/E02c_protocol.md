# E02c protocol: batch-invariant greedy verifier repeatability

## Trigger and rationale

E02b retained a fixed prompt-derived seed and used temperature 0, but still failed: V2det prediction agreement was 17/20 for 4-class and 18/20 for 12-class. This rules out ordinary sampling temperature as a sufficient explanation.

vLLM's official reproducibility guidance states that reproducibility is not guaranteed by default and that online serving requires batch invariance. Its batch-invariance documentation explicitly lists Qwen3-8B among tested models. The installed vLLM 0.14.1 source contains the `VLLM_BATCH_INVARIANT` implementation.

Official sources:

- https://docs.vllm.ai/en/v0.15.0/usage/reproducibility/
- https://docs.vllm.ai/en/stable/features/batch_invariance/

## Frozen inputs and unchanged factors

- Same E01 20-case development dialogue files for V2det and Adaptive-IG.
- Same Qwen3-8B, prompts, prompt-derived request seed, temperature 0, 4,096-token limit, serial execution and two repeats as E02b.
- Adaptive-Risk omitted because its E01 dialogue text is identical to Adaptive-IG.
- Internal holdout and official test remain sealed.

## Single change from E02b

Start online vLLM with `VLLM_BATCH_INVARIANT=1`. The installed implementation requires an explicit supported attention backend, so the server uses `--attention-backend FLASH_ATTN`; this is a prerequisite for batch-invariant mode rather than a result-driven method choice. No request, prompt, seed, temperature or data change is allowed.

## Startup incident

The first launch produced no health check and no diagnosis result file. vLLM raised: batch-invariant mode requires an attention backend from its supported list, but automatic resolution supplied `None`. The dead engine left only the outer health-check loop; it was stopped at 18:29:15 with GPU0 already idle. The rerun adds the required explicit `FLASH_ATTN` backend and retains all experimental inputs/settings.

## Outcomes and decision rule

- Primary: 100% exact prediction agreement across repeats for every strategy/classification.
- Secondary: 100% exact `content + reasoning` agreement.
- If primary passes but secondary fails only because semantically inert wrapper tokens differ, diagnosis labels may be treated as stable but raw-output instability must still be reported.
- If primary fails, single-run free-generation Verifier results remain unsuitable for causal strategy claims; use constrained label scoring or repeated-measurement uncertainty instead.
- No third-run selection, seed search or case exclusion is allowed.
