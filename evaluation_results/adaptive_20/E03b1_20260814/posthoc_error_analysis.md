# E03b1 post-hoc descriptive failure audit

This audit was generated after the frozen gate decision. It does not alter any E03b1 method, threshold, item, or decision.

| Item | Source | Issues | R1 positives | R2 positives |
|---|---|---|---|---|
| control_depression_positive | synthetic_control | raw_json_repeatability_secondary | depression | depression |
| dev_326177305 | e03_development_open_response | raw_json_repeatability_secondary | anxiety, somatic, sleep | anxiety, somatic, sleep |
| dev_337522433 | e03_development_open_response | over_five_positives | depression, anxiety, stress_trauma, somatic, sleep, function, course_history | depression, anxiety, stress_trauma, somatic, sleep, function, course_history |
| dev_350243014 | e03_development_open_response | raw_grounding, raw_json_repeatability_secondary, canonical_state_repeatability, positive_set_repeatability | somatic, sleep | somatic, sleep, function |
| dev_369682855 | e03_development_open_response | raw_json_repeatability_secondary | psychosis | psychosis |
| dev_372751711 | e03_development_open_response | over_five_positives | depression, anxiety, stress_trauma, somatic, sleep, function | depression, anxiety, stress_trauma, somatic, sleep, function |

## Development positive-topic counts (repeat 1)

| Topic | Count |
|---|---:|
| anxiety | 7 |
| compulsion | 1 |
| course_history | 1 |
| depression | 6 |
| function | 6 |
| psychosis | 2 |
| sleep | 12 |
| somatic | 7 |
| stress_trauma | 5 |

Only frozen E03 development responses and synthetic controls were inspected. Internal holdout and official test data were not used.
