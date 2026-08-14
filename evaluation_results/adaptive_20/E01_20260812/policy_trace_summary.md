# E01 policy trace analysis

Extracted 120 traces from 20 cases. Under the frozen rule (questions ≥3, confidence ≥0.85, best IG <0.02), 0/20 cases were eligible to stop.

| Next question | Confidence median [Q1,Q3] | Max confidence | Best IG median [Q1,Q3] | Min best IG | Topic counts |
|---:|---:|---:|---:|---:|---|
| 1 | 0.367 [0.367,0.367] | 0.367 | 0.161 [0.161,0.161] | 0.161 | {'depression': 20} |
| 2 | 0.590 [0.590,0.590] | 0.590 | 0.088 [0.088,0.088] | 0.088 | {'anxiety': 20} |
| 3 | 0.672 [0.334,0.672] | 0.672 | 0.061 [0.061,0.084] | 0.050 | {'compulsion': 12, 'psychosis': 8} |
| 4 | 0.509 [0.364,0.697] | 0.697 | 0.052 [0.051,0.058] | 0.035 | {'compulsion': 7, 'mania': 1, 'psychosis': 12} |
| 5 | 0.454 [0.373,0.622] | 0.727 | 0.029 [0.020,0.036] | 0.017 | {'course_history': 3, 'mania': 4, 'risk': 10, 'somatic': 3} |
| 6 | 0.438 [0.384,0.527] | 0.751 | 0.024 [0.017,0.030] | 0.014 | {'compulsion': 1, 'course_history': 2, 'mania': 3, 'somatic': 14} |

Interpretation: the confidence requirement, not the IG requirement alone, prevents stopping. The first two selected topics are identical for every case, showing that the prior dominates before patient-specific evidence accumulates.

The threshold grid in `policy_trace_summary.json` is descriptive only; no threshold is selected from it.
