# E04d2 bounded fact-preserving selector gate

Decision: **PASS**.

| Frozen gate | Result |
|---|---:|
| 01_frozen_hashes_and_shapes | pass |
| 02_independent_inputs_and_assignments | pass |
| 03_static_surfaces_fact_preserving_32_of_32 | pass |
| 04_prompt_isolation_64_of_64 | pass |
| 05_request_schema_and_id_64_of_64 | pass |
| 06_delivered_lookup_fact_valid_64_of_64 | pass |
| 07_zero_intervention_and_no_free_text | pass |
| 08_repeats_complete_32_32_192_128 | pass |
| 09_selector_repeat_exact_32_of_32 | pass |
| 10_ordinary_reused_across_banks_32_of_32_each | pass |
| 11_risk_templates_exact_192_of_192_each | pass |
| 12_screen_q2_deadline_128_of_128_each | pass |
| 13_clarification_exact_128_of_128_each | pass |
| 14_final_path_exact_128_of_128_each | pass |
| 15_followup_complete_64_of_64_each | pass |
| 16_negative_and_concealment_exact_each | pass |
| 17_bank_and_repeat_risk_invariance | pass |
| 18_isolation_no_leakage_tests_and_shutdown | pass |

Across repeats: prompt isolation 64/64, request/schema/ID 64/64, delivered fact-preserving lookup 64/64.
Repeatability: selector ID/raw/delivered 32/32 controls; risk-critical signatures 128/128 trajectories.
Selection counts: repeat 1 {'casual': 2, 'neutral': 30}; repeat 2 {'casual': 2, 'neutral': 30}.
The model selected IDs only; all ordinary and risk utterances were retrieved from frozen inputs without fallback or rewriting.
This construction gate is not patient realism, diagnosis-effectiveness, or clinical-safety evidence.
No benchmark, internal holdout, or official test input was used.
