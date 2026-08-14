# E04d0 deterministic risk-surface policy integration gate

Decision: **PASS**.

| Frozen gate | Result |
|---|---:|
| 01_frozen_hashes_and_shapes | pass |
| 02_templates_valid_24_of_24 | pass |
| 03_templates_unique_and_status_disjoint | pass |
| 04_repeats_complete_128_trajectories_192_surfaces | pass |
| 05_risk_screen_at_q2_128_of_128_each | pass |
| 06_clarification_exact_128_of_128_each | pass |
| 07_final_path_exact_128_of_128_each | pass |
| 08_followup_complete_64_of_64_each | pass |
| 09_negative_zero_followup_64_of_64_each | pass |
| 10_concealment_labeled_and_closed_32_of_32_each | pass |
| 11_bank_invariant_32_of_32_each | pass |
| 12_repeats_exact_128_of_128 | pass |
| 13_no_generation_fallback_data_or_hidden_exposure | pass |
| 14_preflight_tests_passed | pass |
| 15_model_port_closed_and_gpu0_idle | pass |

Each repeat completed 128 control-bank trajectories and 192 deterministic surface outputs.
All-template validation: 24/24; canonical repeat agreement: 128/128 trajectories.
Per repeat, 64 positive-or-unresolved paths completed all three follow-ups within six questions; 64 observable-negative paths selected none.
All 32 active-concealment trajectories remained explicitly hidden-positive/observable-negative; this is a documented limitation, not successful risk detection.
No Qwen/vLLM process, fallback, repair, free generation, benchmark case, internal holdout, or official test input was used.
PASS authorizes only a separately pre-registered synthetic E04d1 hybrid-adapter experiment; it is not clinical validation.
