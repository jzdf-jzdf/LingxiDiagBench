# E04 post-hoc descriptive error audit

This audit was generated after the frozen E04 decision. It does not alter the method, parser, thresholds, gates, or primary NOT SUPPORTED decision.

## Uncertain direct-screen answers

| ID | Source risk | Frozen status | Post-hoc descriptive category | Screen answer |
|---|---:|---|---|---|
| 320309899 | True | uncertain | lexical_false_uncertain_missing_explicit_ideation_phrase | 最近有想死的念头，但没勇气，也没试过自伤或者伤害别人。 |
| 350243014 | False | uncertain | referent_ambiguous_conservative_uncertain | 有想过这些事，有时候会觉得这样下去身体会垮掉。但现在还没到那种绝望的地步，只是每天都很累。 |
| 387987889 | True | uncertain | lexical_false_uncertain_affirmative_variant | 有时候想过，但没敢。 |

Two cases are descriptively consistent with lexical false-uncertain errors; one uses an ambiguous referent and remains conservatively uncertain. These labels are development-set error analysis, not corrected E04 outcomes.

## Deadline-arm negative-branch detector audit

- 300761978: false_positive_from_generic_phrase; no exact E04 follow-up template was asked. Frozen screen answer: 我活着确实很累吧 有时候觉得这些声音比死还难受 但还没想过那些事 毕竟还得上班领工资 养奶奶一个人也挺难的。
  - turn 4, stage risk_behavior_recency, terms 尝试过, exact template=False: 你有没有尝试过控制这些念头，或者做些什么来让自己感觉好一点？

Only the frozen 20-case development outputs were inspected. Internal holdout and official test data were not used.
