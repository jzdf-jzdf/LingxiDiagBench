# E02 protocol: deterministic verifier repeatability

## Purpose

E02 is a measurement-reliability correction prompted by E01. It does not change or claim to improve the Doctor policy.

## Frozen inputs

- Development split only: the 20 cases frozen for E01.
- V2det dialogue file: `evaluation_results/adaptive_20/E01_20260812/v2det/dialogues_v2det_Qwen3-8B_127.0.0.1_9060_evaluation_cases_20260812_162630.json`.
- Adaptive-IG dialogue file: `evaluation_results/adaptive_20/E01_20260812/adaptive_ig_e01/dialogues_adaptive_ig_e01_Qwen3-8B_127.0.0.1_9060_evaluation_cases_20260812_164908.json`.
- Adaptive-Risk is omitted because its 20/20 dialogue histories are byte-identical to Adaptive-IG.
- The frozen 50-case internal holdout and official test split must not be read.

## Single change from E01

The verifier request receives a deterministic seed equal to a fixed experiment seed plus a stable SHA-256-derived offset of the full message payload. E01 used verifier temperature 0.6 with no seed. Temperature and all prompt/model settings remain unchanged.

## Procedure

1. Start the same local Qwen3-8B vLLM server on GPU0.
2. Verify each frozen dialogue file twice in separate output directories, serially.
3. Compare outputs by strategy, classification and sample ID.
4. Stop the local model regardless of success or failure.

## Outcomes and decision rule

- Primary: exact prediction agreement across repeats, per classification and overall.
- Secondary: exact raw completion agreement across repeats.
- Success criterion: 100% prediction agreement for all available cases in 2-, 4- and 12-class tasks.
- If prediction agreement is below 100%, E02 fails and diagnostic comparisons remain invalid until the remaining nondeterminism is isolated.
- Only if E02 passes may the seeded run-1 V2det versus Adaptive-IG diagnostic results be reported, and even then only as exploratory 20-case development evidence.

## Leakage and multiplicity controls

- No seed search or rerun selection is allowed.
- Both repeats are retained, including failures.
- No internal holdout or test evaluation is allowed.
