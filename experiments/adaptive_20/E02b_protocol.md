# E02b protocol: greedy verifier repeatability

## Trigger

E02 fixed a prompt-derived seed but retained verifier temperature 0.6. Before E02 completed, the fully available V2det repeats showed only 19/20 prediction agreement and 18/20 raw-output agreement in the 12-class task, crossing E02's pre-registered failure boundary. E02b is therefore a correction experiment, not a selected favorable rerun.

## Frozen inputs and unchanged factors

- The same E01 20-case development dialogue files for V2det and Adaptive-IG.
- The same Qwen3-8B model, prompts, 4,096-token verifier limit, serial execution and prompt-derived seed used by E02.
- Two repeats in separate directories.
- Adaptive-Risk remains omitted because its E01 dialogue text is identical to Adaptive-IG.
- Internal holdout and official test remain sealed.

## Single change from E02

Force verifier `temperature=0.0` instead of 0.6. The prompt-derived seed is retained. No other sampling or prompt parameter is changed.

## Outcomes and decision rule

- Primary: 100% exact prediction agreement across repeats for every strategy and classification.
- Secondary: 100% exact agreement of both `content` and `reasoning` fields.
- If primary agreement is below 100%, terminal diagnostic comparisons remain invalid and the next step is to replace stochastic LLM verification with constrained/logit-based classification or repeated-vote uncertainty reporting.
- No seed search, selective third run or case exclusion is allowed.
