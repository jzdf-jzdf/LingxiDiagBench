# E02b execution log

- E02b was pre-registered after E02 crossed its failure boundary and before any greedy-decoding result existed.
- Single change: verifier temperature 0.6 → 0.0; prompt-derived seed and all other settings retained.
- 2026-08-12 17:50:28 +08:00: persistent unit `lingxi-e02b.service` started on GPU0.
- 17:51:04: local Qwen3-8B health check passed; repeat 1 V2det verification started.
- Inputs are the frozen E01 20-case development dialogues only. Internal holdout and official test are not used.
- 17:58:53: repeat 1 V2det completed; repeat 1 Adaptive-IG started.
- 18:05:44: repeat 1 Adaptive-IG completed; repeat 2 V2det started.
- 18:13:21: repeat 2 V2det completed; repeat 2 Adaptive-IG started.
- 18:20:12: repeat 2 Adaptive-IG completed; automatic analysis returned `overall_pass=false`.
- Final primary result: FAIL. V2det prediction agreement was 3/3 (2-class), 17/20 (4-class), and 18/20 (12-class). Adaptive-IG predictions were 100% across all tasks.
- Secondary raw-output agreement also failed: V2det 2-class was 2/3, 4-class 17/20, and 12-class 17/20.
- 18:20:13: unit exited with status 0 and stopped the local model. Port 9060 was down; GPU0/GPU1 each used 15 MiB. GPU2 retained an unrelated pre-existing process.
