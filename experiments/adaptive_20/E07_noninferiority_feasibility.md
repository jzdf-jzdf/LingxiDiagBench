# E07 paired noninferiority feasibility audit

## Decision

**FAIL-CLOSED:** the current 50-case internal holdout is not large enough to support the planned paired diagnostic-accuracy noninferiority claim after observable-negative eligibility filtering. The 100-case pool remains calibration-only and cannot confirm a rule selected on the same cases.

This audit does not select a margin, read a patient ID or dialogue, inspect the internal holdout, materialize calibration cases, call a model, or authorize an experiment.

## Why the earlier plan is not confirmatory

- The formal diagnostic comparison is restricted to a common terminal observable-negative subset. The only available planning proxy is 16/32 frozen deterministic controls (50%); this is a sensitivity assumption, not a clinical prevalence estimate.
- At audited eligibility rates of 40%--60%, 50 total holdout cases yield only 20--30 eligible paired cases.
- Even the deliberately permissive planning scenario (10-point margin, 5% discordance, no true accuracy loss, 80% power) requires 40 eligible cases. The holdout therefore fails even this reference scenario.
- The official Hugging Face metadata currently publishes `train=14,000` and `validation=1,000`, with no `test` split. The local 1,000 validation rows have already been partitioned 930/20/50, and the 930 labels informed policy fitting; they cannot be relabeled as an untouched official test set.

## Planning sensitivity (80% power, one-sided alpha 0.025)

| Margin | Discordance | Assumed true difference | Eligible cases | Total cases at 50% eligibility |
|---:|---:|---:|---:|---:|
| 0.050 | 0.10 | +0.00 | 314 | 628 |
| 0.050 | 0.20 | +0.00 | 628 | 1256 |
| 0.050 | 0.20 | -0.01 | 981 | 1962 |
| 0.075 | 0.20 | +0.00 | 280 | 560 |
| 0.100 | 0.05 | +0.00 | 40 | 80 |

The approximation uses paired correctness discordance, rather than treating S0 and the adaptive policy as independent samples. Required size rises sharply when the margin is narrowed, discordance increases, or a small true accuracy loss is allowed.

## Design consequence

1. Keep the 100-case pool for threshold selection and the authorized one-case runtime smoke only.
2. Keep the 50-case holdout sealed; after a complete freeze it may audit pipeline behavior and estimate effects with wide intervals, but it must not carry the paper's confirmatory noninferiority claim.
3. Before confirmation, choose and justify an algorithmic benchmark margin (not a clinical safety margin), freeze the paired interval method and multiplicity hierarchy, and obtain a new independent sealed evaluation source sized by the eligible-case target.
4. If no new independent source is available, report E07 as exploratory efficiency evidence and do not use the word noninferior.

## Reproduction

```bash
.venv/bin/python experiments/adaptive_20/audit_noninferiority_feasibility_e07.py
```

The JSON and CSV outputs contain all 96 planning scenarios. The script reads only its aggregate design config.

## Method limits

This is a large-sample normal planning approximation for a paired ternary correctness difference. It is intentionally not the final analysis method. The eventual preregistration must separately freeze a paired confidence interval with adequate finite-sample behavior, plus sensitivity analysis. No clinical interpretation is supported without domain expertise.
