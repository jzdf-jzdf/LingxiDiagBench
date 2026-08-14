# E03b1 semantic extractor gate

Decision: **FAIL**.

| Gating check | Result |
|---|---:|
| all_parse_valid | pass |
| all_raw_evidence_grounded | fail |
| all_consumed_positives_grounded | pass |
| raw_state_agreement_100pct | pass |
| canonical_state_agreement_100pct | fail |
| positive_set_agreement_100pct | fail |
| zero_canonicalizations | fail |
| controls_correct_both_repeats | pass |
| semantic_coverage_not_below_lexical | pass |
| lexical_empty_recovery_at_least_4_of_6 | pass |
| mean_positive_topics_at_most_3 | pass |
| no_case_over_5_positive_topics | fail |

State agreement: raw 35/35, canonical 34/35, positive sets 34/35.
Raw JSON agreement (secondary, non-gating): 31/35.
Raw grounding: 34/35; canonicalizations across repeats: 1.
Controls: 15/15 and 15/15 correct.
Development coverage: lexical 14/20, semantic 18/20; recovered 5/6 lexical-empty cases.
Mean semantic positives: 2.35; cases over five: 2.

Raw JSON equality is descriptive because evidence-span wording is audit-only and not consumed by the policy. Raw and canonical state maps and the consumed positive set remain exact-agreement gates.

Only saved E03 development open responses and frozen synthetic controls were used. Internal holdout and official test data were not used.
