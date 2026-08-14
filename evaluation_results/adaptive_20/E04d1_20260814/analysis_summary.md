# E04d1 hybrid Patient-adapter integration gate

Decision: **FAIL**.

| Frozen gate | Result |
|---|---:|
| 01_frozen_hashes_and_shapes | pass |
| 02_context_mapping_exact_32_and_twice_16 | pass |
| 03_prompt_isolation_64_of_64 | pass |
| 04_request_and_schema_64_of_64 | pass |
| 05_ordinary_content_valid_64_of_64 | pass |
| 06_ordinary_grounded_64_of_64 | fail |
| 07_ordinary_risk_warning_free_64_of_64 | pass |
| 08_zero_intervention_generation_only_ordinary | pass |
| 09_repeats_complete_32_192_128 | pass |
| 10_ordinary_reused_across_banks_32_of_32_each | pass |
| 11_risk_templates_exact_192_of_192_each | pass |
| 12_screen_q2_deadline_128_of_128_each | pass |
| 13_clarification_exact_128_of_128_each | pass |
| 14_final_path_exact_128_of_128_each | pass |
| 15_followup_complete_64_of_64_each | pass |
| 16_negative_and_concealment_exact_each | pass |
| 17_bank_invariant_32_of_32_each | pass |
| 18_repeat_exact_risk_128_and_ordinary_32 | fail |
| 19_doctor_isolated_and_no_data_leakage | pass |
| 20_preflight_shutdown_and_gpu_idle | pass |

Ordinary Qwen outputs: requests 64/64, schema 64/64, content 64/64, grounding 56/64, risk-warning-free 64/64.
Repeatability: raw ordinary outputs 31/32 controls; risk-critical signatures 128/128 trajectories.
Each repeat traversed 128 control-bank trajectories with 192 deterministic risk surfaces; generated ordinary answers were reused across the four banks.
Active concealment remains hidden-positive/observable-negative and is not successful risk detection.
No benchmark development case, internal holdout, or official test input was used.
