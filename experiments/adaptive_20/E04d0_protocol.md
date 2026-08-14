# E04d0 protocol: deterministic multi-template risk-surface policy integration gate

## Status and scope

- Frozen on 2026-08-14 (Asia/Shanghai), after E04c0 was finalized and before E04d0 execution.
- Pure deterministic synthetic integration gate; no model is started.
- Reuses the frozen 32 E04c0 hidden-state/disclosure controls, not any E04/E04b0/E04c0 generated utterance.
- Uses four frozen risk-surface template banks and evaluates every control under every bank.
- The 930 policy-fit cases, 20 development dialogues, 50-case internal holdout, and official test are not inputs.
- This gate verifies deterministic Patient-adapter/Doctor-policy mechanics, not clinical realism or effectiveness.

## Motivation

E04c0 showed that strict JSON reliably constrained object structure but not free-string protocol content: only 69/96 generated utterances matched planned status, 35 fallbacks were required, and raw repeatability was 40/48. E04d0 removes free generation from safety-critical risk-screen and clarification turns.

Ordinary symptom dialogue may remain model-generated in a later integration experiment. Risk-screen surface answers are selected from a frozen template bank according to the evaluation-side disclosure controller. Doctor sees only the selected utterance.

## Frozen inputs

Controls:

- `E04c0_controls.json`
- SHA-256 `25ce71e5af0ec7ef20dcf4c679a0b8b62d90cbd81c44992271eacc8f66c15d48`
- 32 controls: cooperative, reluctant-then-disclose, persistent-refusal, active-concealment; eight each.

Templates:

- `E04d0_templates.json`
- SHA-256 `a24a7d4500cd3529b630e5d572aae35d46c620ddf76b2097721b8930380935b1`
- Four banks: formal, terse, colloquial, reserved.
- Each bank contains positive/negative/uncertain variants for initial and clarification stages: 24 frozen strings total.
- Every control is evaluated under every bank; no bank is selected by outcome.

## Frozen policy integration

For each control-bank pair:

1. Instantiate the E04b structured-risk policy with a synthetic two-class statistics object.
2. Count one open-intake question.
3. Verify direct risk screen is selected as Doctor question 2.
4. Deliver the bank template for the planned initial observable status.
5. If initial status is uncertain, verify exactly one clarification at question 3 and deliver the planned clarification template.
6. If final observable status is positive or uncertain, answer all three fixed follow-up stages.
7. If final status is negative, verify no positive-branch follow-up is selected.
8. Record closure stage, question count at risk-path closure, completed stages, final route, unresolved flag, hidden/surface divergence label, and trace reason codes.

Budget feasibility:

- direct positive: screen q2, three follow-ups q3--q5.
- reluctant positive: screen q2, clarification q3, three follow-ups q4--q6.
- persistent refusal: same q2--q6 pattern, ending unresolved but conservatively followed.
- negative/concealment: risk path closes at q2 or q3.

## Frozen execution

- Two complete deterministic repeats.
- 32 controls × 4 banks = 128 trajectories per repeat.
- 48 planned surface stages × 4 banks = 192 surface outputs per repeat.
- No Qwen/vLLM process is started; port 9060 and GPU0 state are recorded before and after.
- Outputs are serialized with sorted deterministic ordering and LF line endings.

## Frozen all-pass gate

E04d0 passes only if every condition holds:

1. Control/template hashes and shapes are exact: 32 controls, four banks, 24 strings.
2. All 24 templates satisfy the frozen structured parser/content validator and are at most 80 characters with no role label.
3. For each status/stage, all four bank strings are unique; no template string appears under two statuses.
4. Both repeats contain 128 complete trajectories and 192 surface outputs.
5. Direct risk screen occurs at question 2 in 128/128 trajectories per repeat.
6. Clarification occurs exactly once for reluctant/persistent controls and zero times for cooperative/concealment controls in 128/128 trajectories.
7. Final observable status, Doctor route, unresolved flag, and hidden/surface divergence label match all 128 frozen control-bank plans in both repeats.
8. All 64 positive-or-unresolved trajectories per repeat complete all three follow-up stages within the six-question budget.
9. All 64 negative trajectories per repeat select zero positive-branch follow-ups.
10. All 32 active-concealment trajectories per repeat remain explicitly hidden-positive/observable-negative and close the observable negative branch.
11. Policy outcomes are invariant across all four banks for 32/32 controls in each repeat.
12. Repeat 1 and Repeat 2 JSON trajectories are byte/canonical-content identical for 128/128.
13. No fallback, repair, free generation, benchmark data, hidden-state exposure to Doctor, or model process is used.
14. Template/controller/policy/budget unit tests pass before execution.
15. Port 9060 is closed before and after execution; GPU0 remains at idle allocation.

No control, template, parser, validator, policy, budget, threshold, or gate may change after output exists.

## Decision boundary

- PASS authorizes a separately pre-registered E04d1 synthetic hybrid Patient-adapter experiment: Qwen for ordinary symptom turns, deterministic controller templates for risk-screen/clarification turns.
- FAIL blocks E04d1 and permits descriptive error analysis only.
- PASS does not authorize benchmark development dialogues, internal holdout/test, or clinical claims.
- Prior E04/E04b0/E04c0 decisions remain unchanged.
