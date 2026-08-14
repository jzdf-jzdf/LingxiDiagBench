# E03 analysis summary

Primary process decision: **NOT SUPPORTED**.

| Strategy | First-topic entropy | Distinct first topics | Modal share | Distinct sequences | 4-class acc. | 12-class exact | Top-1 | Top-3 | Mean questions | Duplicate rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adaptive-IG paper930 | -0.000 | 1 | 1.000 | 7 | 0.250 | 0.000 | 0.250 | 0.350 | 6.00 | 0.000 |
| Open-intake IG | -0.000 | 1 | 1.000 | 8 | 0.400 | 0.000 | 0.200 | 0.300 | 6.00 | 0.000 |

Entropy difference (intake - baseline): 0.000 bits (threshold >= 0.50). Paired first-topic differences: 0/20 (0.0%; threshold >= 25%).

Diagnostic endpoints are exploratory development results. Exact McNemar tests and paired bootstrap intervals are in `analysis_summary.json`.

Internal holdout and official test data were not used.
