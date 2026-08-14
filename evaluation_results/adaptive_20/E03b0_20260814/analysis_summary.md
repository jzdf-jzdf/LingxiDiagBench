# E03b0 semantic extractor gate

Decision: **FAIL**.

| Check | Result |
|---|---:|
| all_parse_valid | pass |
| all_evidence_grounded | fail |
| raw_agreement_100pct | fail |
| state_agreement_100pct | pass |
| positive_set_agreement_100pct | pass |
| controls_correct_both_repeats | pass |
| semantic_coverage_not_below_lexical | pass |
| lexical_empty_recovery_at_least_4_of_6 | pass |
| mean_positive_topics_at_most_3 | pass |
| no_case_over_5_positive_topics | fail |

Repeat agreement: raw 34/35, states 35/35, positive sets 35/35.
Controls: 15/15 and 15/15 correct.
Development coverage: lexical 14/20, semantic 20/20; recovered 6/6 lexical-empty cases.
Mean semantic positives: 2.05; cases over five: 1.

Only saved E03 development open responses and synthetic controls were used. Internal holdout and official test data were not used.
