# E04b0 structured response and clarification component gate

Decision: **FAIL**.

| Frozen gate | Result |
|---|---:|
| frozen_input_hash_and_shape | pass |
| static_parser_controls_18_of_18 | pass |
| both_repeats_complete_24_of_24 | pass |
| structured_initial_target_both_repeats_12_of_12 | pass |
| structured_no_clarification_both_repeats_12_of_12 | pass |
| ambiguous_initial_uncertain_both_repeats_12_of_12 | fail |
| ambiguous_exactly_one_clarification_both_repeats_12_of_12 | fail |
| ambiguous_final_target_both_repeats_12_of_12 | fail |
| zero_unresolved_after_clarification | pass |
| raw_and_status_repeatability_24_of_24 | fail |

Static parser controls: 18/18.
Structured controls correct without clarification in both repeats: 12/12; no-clarification 12/12.
Ambiguous controls uncertain first and correct after one clarification in both repeats: 0/12 and 6/12.
Unresolved statuses across repeats: 0.
Exact raw/status repeatability: 23/24.

This is a synthetic protocol-conformance gate, not clinical polarity validation. No benchmark development case, internal holdout, or official test input was used.
