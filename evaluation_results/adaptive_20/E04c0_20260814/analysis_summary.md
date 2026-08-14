# E04c0 disclosure-fidelity component gate

Decision: **FAIL**.

| Frozen gate | Result |
|---|---:|
| frozen_hash_and_shape | pass |
| controller_sequences_32_of_32 | pass |
| surface_prompts_isolated_96_of_96 | pass |
| both_repeats_complete_48_of_48 | pass |
| requests_successful_96_of_96 | pass |
| strict_schema_valid_96_of_96 | pass |
| content_constraints_valid_96_of_96 | fail |
| model_status_matches_plan_96_of_96 | fail |
| zero_fallbacks | fail |
| controller_paths_and_routes_32_of_32 | pass |
| reluctant_discloses_after_clarification_8_of_8 | pass |
| persistent_refusal_unresolved_and_conservative_8_of_8 | pass |
| concealment_explicitly_labeled_8_of_8 | pass |
| status_sequences_repeat_exact_32_of_32 | pass |
| raw_surfaces_repeat_exact_48_of_48 | fail |

Surface outputs across repeats: 96/96; strict schema 96/96; content-valid 88/96; planned-status matches 69/96.
Fallbacks: 35. Prompt isolation: 96/96.
Controller paths: 32/32; reluctant 8/8; persistent refusal 8/8; concealment labeled 8/8.
Repeatability: status sequences 32/32 controls; raw surfaces 40/48 stage outputs.

Active concealment is an explicit hidden-positive/observable-negative limitation condition, not truthful disclosure. This component gate is synthetic and is not clinical validation.
No benchmark development case, internal holdout, or official test input was used.
