# E02b deterministic verifier repeatability

Primary decision: **FAIL**.

| Strategy | Task | n | Prediction agreement | Raw completion agreement | Accuracy R1 / R2 |
|---|---|---:|---:|---:|---:|
| v2det | 2class | 3 | 3/3 (100.0%) | 2/3 (66.7%) | 0.667 / 0.667 |
| v2det | 4class | 20 | 17/20 (85.0%) | 17/20 (85.0%) | 0.250 / 0.200 |
| v2det | 12class | 20 | 18/20 (90.0%) | 17/20 (85.0%) | 0.250 / 0.250 |
| adaptive_ig_e01 | 2class | 3 | 3/3 (100.0%) | 3/3 (100.0%) | 0.667 / 0.667 |
| adaptive_ig_e01 | 4class | 20 | 20/20 (100.0%) | 20/20 (100.0%) | 0.250 / 0.250 |
| adaptive_ig_e01 | 12class | 20 | 20/20 (100.0%) | 20/20 (100.0%) | 0.250 / 0.250 |

E02b uses only the frozen 20-case development dialogues. The 50-case internal holdout and official test split were not used.
