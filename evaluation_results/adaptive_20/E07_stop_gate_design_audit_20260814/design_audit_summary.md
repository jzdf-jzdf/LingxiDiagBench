# E07 safety-constrained stop-gate design audit

This is a post-hoc component audit on frozen E05 D-arm trajectories. It does not select a diagnostic threshold, estimate a dynamic-stopping effect, or change the E05 **PASS (21/21)** decision.

The diagnostic confidence and information-gain checks were deliberately set to permissive placeholders so that this audit isolates the risk-state disposition logic. Counts use repeat 1 (n=32); repeat 2 produced identical signatures and is not pooled.

| Visible-state disposition | Controls | Meaning |
|---|---:|---|
| `stop_complete` | 16/32 | Observable negative; may enter the separate diagnostic stop gate |
| `escalate_positive_risk` | 8/32 | Positive path complete; end automation and transfer to human pathway |
| `escalate_unresolved_risk` | 8/32 | Persistent uncertainty after clarification/follow-up; transfer to human pathway |

Among the 16 observable-negative regular-stop decisions, 8 are the designed active-concealment controls (hidden positive, observable negative). The gate intentionally has no hidden-state or strategy input, so it cannot solve this blind spot.

## Consequence for E07

A valid E07 must evaluate two gates separately: (1) visible-risk-path completion and escalation correctness, and (2) diagnostic stopping non-inferiority plus question savings. The E01 0.85/0.02 rule stopped 0/20 seen development cases; its post-hoc threshold grid lacks prefix diagnoses and cannot justify selecting 0.70/0.02. Thresholds therefore remain unfrozen until an independent calibration/validation design is authorized.

No model call, benchmark dialogue, internal holdout, or official test input was used in this audit.
