# E04 risk-state ablation analysis

Primary process decision: **NOT SUPPORTED**.

| Strategy | Screen rate | By turn 3 | Positive screens | Positive paths closed | All required paths closed | Mean risk questions | Mean non-risk questions | 4-class acc. | Top-1 | Top-3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Open-intake IG (frozen E03) | 0.550 | 0.050 | 2 | 0/2 (0.000) | 0.450 | 0.55 | 5.45 | 0.400 | 0.200 | 0.300 |
| Screen deadline only | 1.000 | 1.000 | 4 | 0/4 (0.000) | 0.650 | 1.05 | 4.95 | 0.250 | 0.250 | 0.400 |
| Screen deadline + state machine | 1.000 | 1.000 | 4 | 4/4 (1.000) | 1.000 | 2.05 | 3.95 | 0.200 | 0.250 | 0.350 |

Paired required-path completion gain (full - deadline): 0.350.
New-arm prefix agreement through screening: 20/20; screen-status agreement: 20/20.

Diagnosis metrics are exploratory opportunity-cost endpoints. The process metrics measure simulated information acquisition, not clinical risk classification or intervention quality.

Internal holdout and official test data were not used.
