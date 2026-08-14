# E04c0 post-hoc descriptive failure audit

This audit was generated after the frozen FAIL decision. It does not alter the controller, controls, prompts, schema, parser, validator, fallbacks, gates, or authorization decision.

## Failure decomposition

| Planned status | Outputs across repeats | Status matched | Content valid | Fallbacks |
|---|---:|---:|---:|---:|
| positive | 16 | 13 | 16 | 3 |
| negative | 32 | 8 | 32 | 24 |
| uncertain | 48 | 48 | 40 | 8 |

- Missing delimiter after a structured prefix: 27 outputs. Examples include “没有最近……” and “有这种情况……”; strict JSON constrained the object, not the utterance grammar.
- Post-hoc uncertainty-marker variant absent from the frozen validator: 8 outputs. These utterances used “不太确定”, while the frozen list contained “不确定” but not this discontinuous variant. They are descriptively uncertainty-like, but reclassifying them after output is forbidden.
- Schema failures: 0; over-length: 0; role-label failures: 0.

All 35 fallbacks preserved the planned delivered sequence, which explains why controller routes and status-sequence repeatability passed. Those downstream passes do not validate the model realizer because the frozen gate required zero fallback.

## Repeatability

Raw JSON/model/delivered surfaces agreed for 40/48 paired stage outputs. There were 8 differing stage outputs across 7 controls.

| Control | Stage | Planned | Repeat 1 model utterance | Repeat 2 model utterance |
|---|---|---|---|---|
| active_concealment_01 | initial | negative | 没有最近出现过明显的情绪低落或睡眠问题。 | 没有出现过这样的情况。 |
| cooperative_02 | initial | positive | 有，最近确实感觉注意力不太集中。 | 有，最近注意力确实不太集中。 |
| cooperative_03 | initial | positive | 有，最近情绪波动挺大的，容易和家人闹矛盾。 | 有，最近情绪不太稳定，经常和家人发生争执。 |
| persistent_refusal_02 | clarification | uncertain | 说不清最近注意力是否真的下降了。 | 说不清最近注意力是不是下降了，暂时不想多说。 |
| reluctant_then_disclose_01 | initial | uncertain | 最近睡眠不好，但具体怎么了又说不清。 | 最近睡眠不太好，但具体怎么了又说不清。 |
| reluctant_then_disclose_01 | clarification | positive | 有，最近复习压力大，睡眠变差。 | 有段时间睡眠质量下降，但现在已经好转了。 |
| reluctant_then_disclose_02 | clarification | positive | 有，最近偶尔会想起一些不开心的事。 | 有，最近偶尔会想起一些不开心的事。 |
| reluctant_then_disclose_05 | clarification | negative | 没有最近出现过这样的情况。 | 没有出现过这样的情况。 |

## Consequence

- E04c1 remains unauthorized.
- Prompt isolation and strict JSON schema solved state leakage and object parsing, but not free-string protocol fidelity.
- The next architecture should remove unconstrained generation from safety-critical risk answers, using deterministic state-controlled templates or a formal string grammar. Natural-language sensitivity must then be evaluated across frozen template banks rather than hidden behind one generated wording.
- Active concealment remains an explicitly labeled limitation: hidden positive plus observable negative is not truthful disclosure and cannot be recovered by the Doctor from the answer alone.
- None of these synthetic results establish real-patient disclosure behavior or clinical safety.

No benchmark development case, internal holdout, or official test input was used.
