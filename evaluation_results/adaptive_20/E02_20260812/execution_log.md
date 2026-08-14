# E02 execution log

- 2026-08-12 17:17:46 +08:00: persistent unit `lingxi-e02.service` started on GPU0.
- 17:18:21: local Qwen3-8B health check passed.
- 17:18:21–17:26:20: repeat 1, V2det verification.
- 17:26:20–17:33:47: repeat 1, Adaptive-IG verification.
- 17:33:47: repeat 2, V2det verification started.
- During repeat 1, before any repeat comparison existed, the secondary “raw completion agreement” implementation was corrected to compare both `content` and `reasoning`; the pre-registered primary prediction-agreement outcome was unchanged.
- Four deterministic-adapter tests and fifteen policy tests passed (19 total).
- The E01 frozen 20-case development dialogues are the only data inputs. The 50-case internal holdout and official test split were not read.
- 17:41:50: repeat 2, V2det completed; repeat 2, Adaptive-IG started.
- 17:49:17: repeat 2, Adaptive-IG completed; automatic analysis returned `overall_pass=false`.
- Final primary result: FAIL. V2det 12-class prediction agreement was 19/20 and raw-output agreement was 18/20. All other strategy/classification prediction comparisons were 100%.
- 17:49:19: unit exited with status 0 and stopped the local model. Port 9060 was down; GPU0/GPU1 each used 15 MiB. GPU2 retained an unrelated pre-existing process.
- E02b was pre-registered before any greedy-decoding result: retain the seed and change only verifier temperature from 0.6 to 0.0.
