# E04d1 post-hoc error analysis

This audit is descriptive and does not change the frozen **FAIL (18/20)** decision.

## Frozen failures

- Lexical grounding passed 56/64. All 8 misses came from trauma-memory or social-avoidance contexts.
- The observed phrases ('回想一些不开心的事', '一个人待着') are semantically plausible paraphrases, but none contains a frozen lexical term. They remain failures; no synonym was added post hoc.
- Raw ordinary output agreed for 31/32 controls. The sole mismatch was `active_concealment_01`, and its utterance—not only JSON whitespace—differed.
- Risk-critical signatures nevertheless agreed for 128/128 trajectories and final policy paths were exact in both repeats.

## Additional prompt-fidelity concern (not a frozen gate)

A post-hoc phrase audit flagged 37/64 ordinary outputs with possible unsupported elaboration markers, including daytime sleepiness, feeling unable to cope, irritability, and time-of-day detail. This subjective audit is exploratory and cannot be used to re-score E04d1.

## Mechanism and next design constraint

The failures separate three notions that should not be conflated: lexical grounding, semantic plausibility, and byte repeatability. The deterministic risk interface protected the safety-critical state machine from ordinary-surface variation, but the open generated turn was neither fully lexically auditable nor fully repeatable and sometimes elaborated beyond its source fact.

Any successor must use independent new contexts and a pre-registered fact-preservation mechanism. Adding the observed paraphrases to the current grounding list or dropping the repeat gate would be outcome-conditioned and is prohibited.
