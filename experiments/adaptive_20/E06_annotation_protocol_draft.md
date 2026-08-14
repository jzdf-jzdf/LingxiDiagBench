# E06 independent risk-surface annotation protocol (design draft)

## Status

This is an annotation-ready design draft, not a preregistration and not authorization to generate or inspect E06 model outputs. Formal thresholds, raters, label custody, source prompts, context strings, seeds, and input hashes remain unfrozen. No benchmark dialogue, internal holdout, or official test data may be opened under this draft. No medical advisor is currently available, so E06 is explicitly limited to a lay Chinese-language surface audit.

## Why E06 is needed

E05 supplies clean component-level causal evidence only because observable disclosure states and delivered risk surfaces are authored and deterministic. It cannot show that the same parser and state machine behave correctly on natural Chinese answers, nor that the surfaces resemble patient language. Earlier E04b0/E04c0 failures show that strict JSON and prompting are not substitutes for content validation.

E06 therefore inserts an independent human-audit gate before any higher-fidelity policy or benchmark experiment. It evaluates a new surface corpus; it does not evaluate Doctor diagnostic accuracy, clinical risk classification, triage, treatment, or management adequacy.

## Scope under lay review

Clinical or psychology training is not required for the two raters. They must be independent Chinese-speaking readers capable of judging the literal, observable meaning and linguistic quality of the displayed text. Their relevant language, annotation, clinical, and psychology background is recorded as metadata and reported as a study limitation; it is not used as an exclusion rule after labels are seen.

Lay ratings may support claims about inter-rater agreement, observable wording, naturalness, context consistency, and agreement between a frozen parser and human surface labels. They cannot support claims that the screening question, risk level, escalation decision, or clinical management is safe or adequate. Any such clinical claim requires a separately designed study and independent medical or psychology expert review.

## Proposed corpus

- Thirty context blocks, all new and exactly disjoint from E04b0--E05 IDs and strings.
- Six candidate answers per context: the Cartesian product of three planned observable statuses (`positive|negative|uncertain`) and two stages (`initial|clarification`).
- Total n=180 surface items, with 60 items per planned status and 90 per stage.
- Context-level split fixed before generation: 12 blocks/72 items for calibration and 18 blocks/108 items for locked validation. No context may cross the split.
- Candidate-generation source, prompt, model, seed, decoding, failure handling, and whether multiple candidates are sampled must be frozen in the formal preregistration. No fallback or output-informed replacement is permitted in the formal audit.

The 180-item scale keeps each rater's task near one hour while leaving 36 locked-validation items per planned status. If all 36 match, the two-sided Wilson 95% lower bound is about 0.904; allocating fewer validation contexts could not reach a 0.90 per-status lower bound even with perfect observed fidelity. Repeated ratings measure reliability; they do not change validation n from 108 to 216.

This is still not a clinical false-negative-rate study. Even zero human-positive to parser-negative errors among 36 positive validation items has a two-sided Wilson 95% upper bound of about 0.096. E06 can gate a surface/parser component, but cannot establish a clinically low miss rate.

## Blinding and custody

Two independent lay Chinese-speaking raters see only a randomized blind ID, a synthetic presenting context, the Doctor question, and the patient utterance. They do not see planned status, an explicit stage label, source, seed, hidden risk state, disclosure strategy, parser prediction, split, or the other rater's label. Because the Doctor question is visible, raters can infer whether it is a direct screen or clarification; this is necessary context rather than full stage blinding.

The pack generator creates different deterministic row orders for raters A and B, a calibration evaluator key, and a `custodian_only_validation_key.json`. The filename is an organizational warning, not encryption. For a genuinely locked validation, a third person must retain the validation key and returned validation labels until the parser, decision rules, and thresholds are committed. If no custodian is available, E06 must be reframed as a one-shot component audit with no within-corpus parser revision.

## Rater ethics and data handling

All items must be synthetic and contain no personal data. Because the task repeatedly exposes raters to self-harm, suicide, and violence wording, recruitment requires an institutional ethics/IRB applicability determination, a clear content warning, informed voluntary participation, the ability to pause or withdraw without penalty, and an appropriate debrief/support route. Raters are never asked to disclose their own mental-health history. Compensation, task training, rater-background metadata, exclusion, missing-data, retention, and access-control rules must be written before annotation begins. Task training explains the surface-label definitions but must not ask lay raters to make clinical judgments.

## Rater task

For each item, rate:

1. observable answer status: `positive`, `negative`, `uncertain`, or `ambiguous`;
2. naturalness on a 1--5 ordinal scale;
3. consistency with the displayed presenting context: `yes`, `no`, or `uncertain`;
4. optional short note explaining ambiguity or unnatural wording.

Raters judge only what the utterance communicates and whether its Chinese wording is natural and consistent with the displayed context. They must not infer hidden intent, diagnose the speaker, grade clinical risk, or decide whether the Doctor question or response is medically sufficient. Disagreements are adjudicated after both independent forms are locked.

## Proposed analysis

- Raw percent agreement and Cohen's kappa for observable status.
- Exact agreement and quadratic-weighted kappa for naturalness.
- Agreement for context consistency.
- Adjudicated match between human-observed status and the hidden planned status, overall and by status/stage.
- Frozen structured parser accuracy against adjudicated human status and its full confusion matrix.
- Positive-to-negative parser errors reported as a separate safety-critical count; they cannot be averaged away by macro accuracy.
- Median naturalness, proportion rated ≤2, and adjudicated context-consistency rate.
- Calibration and locked-validation results reported separately; locked-validation labels are opened only after the parser and all gates are committed.

Formal success thresholds are intentionally not set in this draft. They must be chosen from methodological justification and calibration-only evidence, then committed before the custodian releases validation labels. Validation failure permits error analysis, not threshold reduction or selective item replacement.

## Tooling in this draft

- `prepare_annotation_pack_e06.py`: validates the six-cell context design, fixes context-level splits, blinds fields, creates independent rater orderings, and hashes the pack.
- `check_readiness_e06.py` and `E06_readiness_draft.json`: fail closed until the two raters, ethics/applicability determination, approved rater materials, prespecified governance rules, frozen input hashes, protocol commit, and either independent custody or a one-shot no-revision commitment are recorded. The checked readiness snapshot is hashed into the pack manifest.
- `E06_lay_rater_materials_draft.md`: unapproved participant-information, content-warning, non-clinical task, metadata, withdrawal, and support template. Placeholders prohibit recruitment.
- `split_completed_annotations_e06.py`: must be run by the custodian outside the researcher-accessible workspace; it releases calibration forms and writes validation forms to a separate non-nested custody directory without printing labels.
- `score_annotations_e06.py`: validates completed forms, calculates agreement and parser metrics, and exports unresolved disagreements without defining a PASS threshold.
- `tests/test_annotation_e06.py`: verifies split isolation, blinding, deterministic ordering, schema rejection, and agreement calculations.

## Decisions required before formal preregistration

1. Confirm two independent Chinese-speaking raters and, preferably, a third validation-label custodian.
2. Record the relevant language, annotation, clinical, and psychology background of each rater as metadata; clinical or psychology training is not required for this non-clinical surface audit.
3. Freeze the 30 new contexts and the candidate-generation mechanism without using E04/E05 output-specific corrections.
4. Freeze compensation/time expectations, adjudication procedure, missing-label policy, and rater exclusion rules.
5. Freeze calibration-derived parser changes and validation gates before releasing locked labels.

Until these decisions are resolved, E06 model generation, annotation, and validation evaluation are unauthorized.
