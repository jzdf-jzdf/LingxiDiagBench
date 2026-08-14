# E02c execution log

- E02c was pre-registered after E02b failed and before any batch-invariant result existed.
- Single experimental change from E02b: enable vLLM batch invariance. The installed implementation requires an explicit supported attention backend.
- 18:27:57: first startup attempt began.
- 18:28:09: engine initialization failed before health check or any diagnosis result. Root cause: batch-invariant mode received automatic attention backend `None`; vLLM required one of `FLASH_ATTN`, `FLASHINFER`, `FLASH_ATTN_MLA`, or `TRITON_MLA`.
- 18:29:15: dead-engine health-check loop stopped; no diagnosis result file existed; GPU0 was 15 MiB.
- Protocol/config updated before rerun to make the required backend explicit as `FLASH_ATTN`. This is an enabling compatibility fix, not result-driven tuning.
- Internal holdout and official test are not used.
- 18:29:45: rerun service launched with `VLLM_BATCH_INVARIANT=1` and explicit `FLASH_ATTN`.
- 18:30:27: model health check passed; verification began.
- Repeat 1: V2det 18:30:27–18:39:17; Adaptive-IG 18:39:17–18:47:09.
- Repeat 2: V2det 18:47:09–18:55:57; Adaptive-IG 18:55:57–19:03:50.
- 19:03:50: all 172 requests completed and the frozen decision rule returned `overall_pass=true`.
- Prediction and raw-completion agreement were both 100% for every strategy and classification task.
- 19:03:51: exit trap stopped the local model; the user service was inactive.
- Post-run shutdown audit: port 9060 closed, no vLLM process bound to 9060, GPU0 memory 15 MiB. GPU2's unrelated pre-existing workload was left untouched.
