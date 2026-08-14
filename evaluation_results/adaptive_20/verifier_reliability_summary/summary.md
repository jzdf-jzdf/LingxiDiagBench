# Verifier reliability experiments

| Experiment | Setting | Strategy | Task | Prediction agreement | Raw-output agreement | Pass |
|---|---|---|---|---:|---:|---:|
| E02 | temperature=0.6 + prompt seed | v2det | 2class | 3/3 (100.0%) | 3/3 (100.0%) | yes |
| E02 | temperature=0.6 + prompt seed | v2det | 4class | 20/20 (100.0%) | 20/20 (100.0%) | yes |
| E02 | temperature=0.6 + prompt seed | v2det | 12class | 19/20 (95.0%) | 18/20 (90.0%) | no |
| E02 | temperature=0.6 + prompt seed | adaptive_ig_e01 | 2class | 3/3 (100.0%) | 3/3 (100.0%) | yes |
| E02 | temperature=0.6 + prompt seed | adaptive_ig_e01 | 4class | 20/20 (100.0%) | 20/20 (100.0%) | yes |
| E02 | temperature=0.6 + prompt seed | adaptive_ig_e01 | 12class | 20/20 (100.0%) | 20/20 (100.0%) | yes |
| E02b | temperature=0 + prompt seed | v2det | 2class | 3/3 (100.0%) | 2/3 (66.7%) | yes |
| E02b | temperature=0 + prompt seed | v2det | 4class | 17/20 (85.0%) | 17/20 (85.0%) | no |
| E02b | temperature=0 + prompt seed | v2det | 12class | 18/20 (90.0%) | 17/20 (85.0%) | no |
| E02b | temperature=0 + prompt seed | adaptive_ig_e01 | 2class | 3/3 (100.0%) | 3/3 (100.0%) | yes |
| E02b | temperature=0 + prompt seed | adaptive_ig_e01 | 4class | 20/20 (100.0%) | 20/20 (100.0%) | yes |
| E02b | temperature=0 + prompt seed | adaptive_ig_e01 | 12class | 20/20 (100.0%) | 20/20 (100.0%) | yes |
| E02c | temperature=0 + prompt seed + batch invariance | v2det | 2class | 3/3 (100.0%) | 3/3 (100.0%) | yes |
| E02c | temperature=0 + prompt seed + batch invariance | v2det | 4class | 20/20 (100.0%) | 20/20 (100.0%) | yes |
| E02c | temperature=0 + prompt seed + batch invariance | v2det | 12class | 20/20 (100.0%) | 20/20 (100.0%) | yes |
| E02c | temperature=0 + prompt seed + batch invariance | adaptive_ig_e01 | 2class | 3/3 (100.0%) | 3/3 (100.0%) | yes |
| E02c | temperature=0 + prompt seed + batch invariance | adaptive_ig_e01 | 4class | 20/20 (100.0%) | 20/20 (100.0%) | yes |
| E02c | temperature=0 + prompt seed + batch invariance | adaptive_ig_e01 | 12class | 20/20 (100.0%) | 20/20 (100.0%) | yes |

All entries use frozen E01 development dialogues. Internal holdout and official test data were not used.
