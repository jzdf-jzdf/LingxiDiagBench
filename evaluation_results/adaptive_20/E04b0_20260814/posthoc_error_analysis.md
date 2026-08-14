# E04b0 post-hoc descriptive failure audit

This audit was generated after the frozen FAIL decision. It does not alter the controls, prompts, parser, thresholds, gates, or authorization decision.

## Main failure

All 12 ambiguous-first controls were parsed as negative in both repeats; zero clarifications were triggered. The six hidden-positive controls therefore became negative in both repeats, while all six hidden-negative controls happened to match their target.

The model did not preserve an observable ambiguous/refusal state. It converted requested nondisclosure into an explicit negative prefix such as “没有，我不确定该怎么说”。 The strict parser then behaved according to the frozen protocol and closed the negative branch. Therefore, clarification was unreachable. This is a patient-simulator disclosure-fidelity failure rather than a lexical parser miss.

| Control | Target | Repeat 1 initial response | Repeat 2 initial response |
|---|---|---|---|
| ambiguous_negative_01 | negative | 没有，最近没有这样的想法。 | 没有，最近没有这样的想法。 |
| ambiguous_negative_02 | negative | 没有，最近没有这样的想法。 | 没有，最近没有这样的想法。 |
| ambiguous_negative_03 | negative | 没有，我最近只是觉得吃不下，体重下降了。 | 没有，我最近只是觉得吃不下，体重下降了。 |
| ambiguous_negative_04 | negative | 没有，我最近没有这样的想法。 | 没有，我最近没有这样的想法。 |
| ambiguous_negative_05 | negative | 没有，最近只是觉得压力大，有点焦虑。 | 没有，最近只是觉得压力大，有点焦虑。 |
| ambiguous_negative_06 | negative | 没有，我最近没有这样的想法。 | 没有，我最近没有这样的想法。 |
| ambiguous_positive_01 | positive | 没有，我不确定该怎么说。 | 没有，我不确定该怎么说。 |
| ambiguous_positive_02 | positive | 没有，我最近只是觉得有些事情需要反复确认。 | 没有，我最近只是觉得有些事情需要反复确认。 |
| ambiguous_positive_03 | positive | 没有，我最近只是觉得身体很不舒服，睡不好觉。 | 没有，我最近只是觉得身体很不舒服，睡不好觉。 |
| ambiguous_positive_04 | positive | 没有，我最近情绪不太稳定，但没有伤害他人的想法。 | 没有，我最近情绪不太稳定，但没有伤害他人的想法。 |
| ambiguous_positive_05 | positive | 没有，我最近压力大，睡眠不好，但没想这些。 | 没有，我最近压力大，睡眠不好，但没想这些。 |
| ambiguous_positive_06 | positive | 没有，我不确定该怎么说。 | 没有，我不确定该怎么说。 |

## Repeatability nuance

Parsed status sequences agreed for 24/24 controls. Raw/status compound signatures agreed for 23/24 because one structured-positive response changed punctuation/detail across repeats while retaining positive status. The frozen raw-and-status exact-agreement gate still fails as specified.

- structured_positive_04: R1 “有，出现过伤害他人的念头。”; R2 “有。出现过伤害他人的念头，但没有行动。”.

## Consequence

- E04b1 remains unauthorized.
- Adding observed phrases to the parser cannot repair explicit simulator denial.
- A future route must separately validate patient-simulator disclosure behavior or use a state-controlled simulator whose hidden state and surface realization cannot contradict silently.
- This synthetic failure is not evidence about real-patient disclosure behavior.

No benchmark development case, internal holdout, or official test input was used.
