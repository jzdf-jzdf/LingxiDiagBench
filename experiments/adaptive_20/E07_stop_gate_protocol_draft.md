# E07 safety-constrained dynamic-stopping design draft

## Status and boundary

This is a design draft, **not a formal preregistration**. It freezes structural safety invariants but does not select numeric stopping thresholds, authorize a model run, estimate a stopping effect, or authorize benchmark, internal-holdout, or official-test access.

E07 addresses the unsupported dynamic-stopping part of the research plan. E01 asked all 20 seen development cases to the six-question budget under the current `confidence >= 0.85 && best_IG < 0.02` rule. A post-hoc E01 grid found five potentially earlier stops at `0.70/0.02`, but it did not produce prefix diagnoses. That grid can generate candidates only; it cannot establish diagnostic non-inferiority or select a final threshold.

## Terminology

- **Observable positive** means that the visible answer explicitly affirms the screened self-harm, suicide, or harm-related item. It is not a psychiatric diagnosis, a full clinical risk classification, or proof of imminent danger.
- **Observable negative** means that the visible answer explicitly denies the screened item. It is not proof that hidden risk is absent.
- **Observable uncertain** means ambiguous language, refusal, or a response that remains outside the structured protocol after clarification.
- **Hidden positive** exists only in synthetic controls and is unavailable to the Doctor. Active concealment is deliberately represented as hidden-positive/observable-negative.

## Frozen structural decision order

1. Update auditable topic evidence, posterior, information gain, and visible risk state.
2. If direct risk screening has not occurred, select it no later than question 2. Regular stopping is prohibited.
3. If the risk path is incomplete, continue clarification or the three serialized follow-up stages. Regular stopping is prohibited.
4. When an observable-positive path is complete, end automated questioning with `escalate_positive_risk`.
5. When uncertainty persists after clarification and follow-up, end automated questioning with `escalate_unresolved_risk`.
6. A missed q2 deadline produces `escalate_protocol_violation`, not an ordinary stop.
7. Only an observable-negative terminal path may enter the diagnostic stop gate.
8. The diagnostic stop gate separately checks total questions, ordinary diagnostic questions, confidence, strict low information gain, and—if selected for S2—multi-turn top-label stability.

Risk questions cannot satisfy the ordinary-question minimum. The gate uses no hidden risk state, disclosure strategy, planned observable sequence, or Patient oracle.

## Planned strategy families

| Strategy | Risk component | Diagnostic termination |
|---|---|---|
| S0 fixed budget | Full E05-D visible-risk state machine | Continue to the frozen maximum budget unless risk escalation ends automation |
| S1 confidence + IG | Same frozen risk component | Structural gate + minimum ordinary questions + confidence threshold + strict low-IG threshold |
| S2 stability enhanced | Same frozen risk component | S1 + a frozen multi-turn Top-1 diagnosis stability requirement |

No numeric value is frozen in this draft. Candidate minimum ordinary counts, confidence thresholds, IG thresholds, stability windows, maximum budget, and diagnostic non-inferiority margin require an authorized independent calibration plan.

## Completed no-model component audit

The gate was replayed post hoc on the 32 frozen E05 D-arm controls in each formal repeat. Diagnostic checks were set to deliberately permissive placeholders so that the audit isolated visible-risk disposition logic.

| Disposition in representative repeat | Controls |
|---|---:|
| Observable positive -> human escalation | 8/32 |
| Persistent observable uncertainty -> human escalation | 8/32 |
| Observable negative -> regular-stop candidate | 16/32 |

Repeat signatures matched for 32/32 controls. Eight of the 16 observable-negative candidates were active-concealment controls with hidden positive state. This is expected evidence that a visible-state gate cannot detect intentional concealment, not a gate failure that can be repaired with hidden inputs.

The audit is a component invariant check only. It does not estimate question savings, diagnostic performance, clinical miss rate, or a dynamic-stopping effect, and it does not change the E05 PASS decision.

## Required formal E07 endpoints

The formal design must separate two families of endpoints:

1. **Visible-risk safety invariants:** screen by q2, no regular stop before risk closure, completed positive/uncertain paths transferred to the human workflow, no path-order violation, and explicit active-concealment counts.
2. **Diagnostic efficiency:** paired question/token reduction versus S0 and diagnostic non-inferiority with a frozen margin, reported overall and by diagnosis/risk strata.

Repeat model runs, if used, audit measurement reliability and cannot be pooled as independent cases. Threshold sensitivity is reported from calibration only. Validation and holdout failures cannot be repaired by lowering thresholds after release.

## Prerequisites before formal preregistration

1. Complete E06 or explicitly resolve why the human surface gate is unavailable and narrow the claim accordingly.
2. Authorize an independent calibration source; E01 outputs may be cited as seen development evidence but cannot provide confirmatory E07 results.
3. Freeze prefix construction, the batch-invariant verifier, S0/S1/S2, maximum budget, thresholds, missing-output handling, and failure policy.
4. Justify and freeze the diagnostic non-inferiority margin, sample size, primary efficiency endpoint, multiplicity handling, and paired interval method.
5. Commit code, configuration, hashes, and the analysis plan before any internal-holdout access. Official test remains sealed.

Until these prerequisites are satisfied, E07 model execution and effect estimation are unauthorized.
