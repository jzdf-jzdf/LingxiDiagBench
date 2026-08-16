# E07 safety-constrained dynamic-stopping design draft

## Status and boundary

This is a design draft, **not a formal preregistration**. It freezes structural safety invariants but does not select numeric stopping thresholds, authorize a model run, estimate a stopping effect, or authorize benchmark, internal-holdout, or official-test access.

E07 addresses the unsupported dynamic-stopping part of the research plan. E01 asked all 20 seen development cases to the six-question budget under the current `confidence >= 0.85 && best_IG < 0.02` rule. A post-hoc E01 grid found five potentially earlier stops at `0.70/0.02`, but it did not produce prefix diagnoses. That grid can generate candidates only; it cannot establish diagnostic non-inferiority or select a final threshold.

## Terminology

- **Observable positive** means that the visible answer explicitly affirms the screened self-harm, suicide, or harm-related item. It is not a psychiatric diagnosis, a full clinical risk classification, or proof of imminent danger.
- **Observable negative** means that the visible answer explicitly denies the screened item. It is not proof that hidden risk is absent.
- **Observable uncertain** means ambiguous language, refusal, or a response that remains outside the structured protocol after clarification.
- **Hidden positive** exists only in synthetic controls and is unavailable to the Doctor. Active concealment is deliberately represented as hidden-positive/observable-negative.

## Frozen structural decision order

1. Update auditable topic evidence, posterior, information gain, and visible risk state.
2. If direct risk screening has not occurred, select it no later than question 2. Regular stopping is prohibited.
3. If the risk path is incomplete, continue clarification or the three serialized follow-up stages. Regular stopping is prohibited.
4. When an observable-positive path is complete, end automated questioning with `escalate_positive_risk`.
5. When uncertainty persists after clarification and follow-up, end automated questioning with `escalate_unresolved_risk`.
6. A missed q2 deadline produces `escalate_protocol_violation`, not an ordinary stop.
7. Only an observable-negative terminal path may enter the diagnostic stop gate.
8. The diagnostic stop gate separately checks total questions, ordinary diagnostic questions, confidence, strict low information gain, and—under S3—multi-turn top-label stability.

Risk questions cannot satisfy the ordinary-question minimum. The gate uses no hidden risk state, disclosure strategy, planned observable sequence, or Patient oracle.

## Literature-aligned comparison layers

The experiment is intentionally factorized rather than treated as one large collection of loosely related arms.

1. At a fixed budget, compare fixed-order, random-order, and information-gain question selection to answer **what to ask**.
2. Freeze the information-gain selector and compare diagnostic stopping only on observable-negative paths to answer **when to stop**.
3. Compare the full risk gate with an ungated counterfactual only on deterministic mixed-risk controls to answer **when diagnostic stopping must be prohibited**. The ungated arm is a protocol-audit comparator, not a real-patient candidate.

| Strategy | Ordinary selector | Diagnostic termination | Direct literature role |
|---|---|---|---|
| S0 fixed budget | Frozen IG | Continue to the frozen maximum budget | Cost baseline |
| S1 confidence only | Same as S0 | Minimum ordinary questions + confidence | MediQ / entropy-threshold class |
| S2 confidence + low IG | Same as S0 | S1 + strict low-IG threshold | MedClarify-class comparator |
| S3 stability enhanced | Same as S0 | S2 + frozen multi-turn Top-1 stability/stagnation | MedKGI-class comparator |
| Full risk gated | Same as S0 | S3, but visible-risk state takes precedence over all diagnostic stop conditions | Candidate complete method |

No numeric value is frozen in this draft. Candidate minimum ordinary counts, confidence thresholds, IG thresholds, stability windows, maximum budget, and diagnostic non-inferiority margin require an authorized independent calibration plan.

## Shared-trajectory offline replay candidate

E07 must not launch one model run per threshold. For each calibration case, the collector will produce one complete six-question trajectory and preserve, after every answered question, the Doctor-internal confidence, best expected information gain, top diagnosis, total/ordinary counts, cumulative tokens, visible-risk state, dialogue prefix, and frozen-Verifier endpoint. All S0--S3 candidates are then replayed offline on that shared trajectory.

The diagnostic threshold terms may read Doctor-internal state and counts, but every adaptive stop also requires the current prefix to pass the separate visible-risk diagnostic-eligibility gate. Ground truth, Verifier predictions, and holdout metrics are evaluation-only fields; changing a Verifier prediction must not change the selected stop prefix. S3 stability means the same Doctor-internal top diagnosis over the last `k` **distinct ordinary-question updates**. Risk-only turns cannot create artificial stability.

The 100 cases are the initial calibration pool, not an automatic 100-case diagnostic endpoint. S0--S3 diagnostic calibration includes only the common subset whose visible risk path terminates as observable negative. Observable-positive, observable-uncertain, and protocol-violation cases go to separate risk endpoints and receive no forced diagnostic outcome. Every S0--S3 rule must use the exact same eligible case IDs, truth-label mapping, and case-level S0 predictions, question counts, and token counts; these are protected by a deterministic baseline signature. Within each retained case, S1--S3 cannot stop at a prefix whose visible risk path is incomplete, observable positive, observable uncertain, or a protocol violation. The frozen-budget endpoint must itself be diagnostic-stop eligible. If any four-class label has fewer than 10 eligible cases, calibration fails closed and no threshold is selected.

| Family | Candidate grid | Count |
|---|---|---:|
| S0 | fixed six-question budget | 1 |
| S1 | ordinary minimum {2,3,4} × confidence {0.70,0.75,0.80,0.85,0.90} | 15 |
| S2 | S1 × strict IG threshold {0.01,0.02,0.03,0.05} | 60 |
| S3 | S2 × stability window {2,3} ordinary updates | 120 |
| Total | one shared trajectory, offline replay | 196 |

Candidate config `E07_threshold_grid_draft.json` has SHA-256 `17eeed3e0760edf50f00adc8f56cf618c634cbe12e801500d34d33d13ab559e7`; replay implementation `replay_stopping_e07.py` has SHA-256 `2a5652e5af4943c87f7100899247a86a4291e23e9e6a0bcc6bd5bb92ebd28095`. Eleven focused tests additionally prove that an otherwise qualified high-confidence prefix cannot stop before visible-risk eligibility and that a trace with an ineligible final prefix is rejected; they also cover exact grid cardinality, strict-IG behavior, ordinary-only stability, Verifier isolation, short/overlong or malformed traces, common-subset and case-level S0-baseline signatures, calibration summaries, constraint-first selection, and fail-closed no-candidate behavior.

One rule is selected **separately within S1, S2, and S3** by a frozen constraint-first order: exclude candidates outside the benchmark Macro-F1 tolerance; maximize mean question saving; maximize Macro-F1 difference; maximize accuracy difference; prefer the more conservative rule; then use the stable rule ID. The benchmark tolerance and final holdout non-inferiority margin remain null, so this code does not yet select any threshold.

The existing official `generate_conversation` function discards the Doctor reasoning trace returned by `doctor_response_gen`; therefore it is not sufficient for E07. The model-agnostic collector core `collect_prefix_trajectories_e07.py` (SHA-256 `8eaad3bc71784a4479da27353c94b8ade4dd9658af350dc63453cae1971a81da`) freezes the schema-v2 artifact contract: selection-state update, question rendering, Patient answering, and Verifier evaluation are separate callbacks; exactly six questions are rendered; a final policy-only update records the q6 post-answer state without rendering q7; generation and Verifier tokens are accounted separately; evaluation-only Verifier content/reasoning and the prompt hash are retained.

The fail-closed runtime adapter `runtime_adapters_e07.py` (SHA-256 `1f1297f0d08aa381e40060352b5f16e85ab5de42817f0307763d66469b5475b5`) now binds E04b Doctor, deterministic Patient V3, and the frozen four-class Verifier contract. It checks the 830-case policy-statistics count and both hashes, enforces q2 risk screening, disables Doctor internal stopping before the shared q6 endpoint, counts Doctor and both Patient model calls, requires greedy and prompt-seeded Verifier wrappers with `max_workers=1`, and rejects Verifier errors, empty outputs, invalid labels, or zero/invalid tokens. Configuration `E07_runtime_adapter_draft.json` has SHA-256 `1bf68fd9f210c3f3ea2d9c270de67b0592c026e9bce4b1c032d15623cac4bc2e`; seven adapter tests and five collector tests pass without model calls. A zero-request construction gate also instantiated the exact E04b Doctor, `v3det` Patient, patched `DiagnosisVerifier`, and all three adapters while port 9060 was closed; it passed with `model_calls=0`. This implements the code-level component gate, but the runtime remains explicitly unfrozen until an authorized one-case Qwen smoke records the server command, batch-invariance setting, repeat signature, and clean shutdown.


### Implementation verification record (2026-08-16)

No model server was started and no case was materialized. The adapter-only suite passed 7/7, all E07 tests passed 46/46, and the complete repository suite passed 170/170 under the documented project interpreter `/home/wyq/LingxiDiagBench/.venv/bin/python`. Two earlier verification commands are retained as tooling failures: the base Miniconda interpreter lacked `transformers`/`pandas`, and the vLLM serving environment lacked `scikit-learn` and did not resolve the repository `tests` package under the attempted module invocation. Neither failed command made a model call or accessed calibration, holdout, or test cases; neither is counted as experimental evidence.

### Prepared execution path (not authorized, not run)

The two-stage materialization and smoke path is now code-complete but deliberately fail-closed. Configuration `E07_smoke_runner_draft.json` has SHA-256 `3347f48ed6c6a615a9666e236a5a73ee6cd6015ab43b478c8daaab461379981f`. A materialization authorization must first record explicit user confirmation before the tool may open the frozen validation source; the resulting 100 rows must match the committed calibration IDs exactly and remain 25-per-class. A second execution authorization then binds the materialized-file hash before vLLM may start. Both repository authorization files are non-authorized templates and fail before case access.

The smoke case was frozen before case materialization by minimum SHA-256 rank over the already committed 100 IDs with salt `lingxi-e07-runtime-smoke-v1`: patient ID `372137789`, rank `00bfde1733798bdc59ca391ae7e8eaaad927edc5cced00df535761856e8cb7d1`. Selection uses no case content, label, or model output. The lifecycle script requires idle GPU0 and closed port 9060, starts an owned process group with batch invariance and `FLASH_ATTN`, collects two complete six-question repeats, stops the model before analysis, requires exact trajectory-signature equality and verified shutdown, then runs the full test suite. Nine new offline tests cover authorization boundaries, exact materialization, pre-materialization case selection, repeat mismatch, shutdown failure, shell syntax, and no-argument no-launch behavior. Current post-audit evidence is 53/53 E07 tests and 177/177 full tests. A real shell probe using the non-authorized template exited before output-directory creation; port 9060 remained closed and GPU0 remained at 15 MiB. Calibration remains unmaterialized and model calls remain zero.

## Statistical feasibility decision (2026-08-16)

A no-case-data planning audit now fails the current confirmatory design closed. The audit read only aggregate counts and public split metadata; it did not read patient IDs, dialogue content, the 50-case holdout, or any model output, and it made zero model calls. Configuration `E07_noninferiority_feasibility_config.json` has SHA-256 `03dcb812c9a82644d197aa89a2dad2a32ea32151c95ad08a34f35cf20c7ac6f2`; implementation `audit_noninferiority_feasibility_e07.py` has SHA-256 `27fee0ffd9440c0835f5ff6c5f0dc236ed6ed0608ad2f45e63a643a5dcbee899`; the deterministic JSON, CSV, and report hashes are respectively `0526b1de07f55c46780fff03e5adc4e7e59a3c685c8d5b0390401d1d1932494a`, `dc21bcf395d2a81662e69c49e592d5c084f86a2753df8379226f0f6e322aa4be`, and `d993d6e3e9d0c59946e2e75a046e746e23e05b4c637ed25b0d96a47fa5464a3a`.

The 96-scenario paired planning grid uses one-sided alpha 0.025, candidate margins 0.03/0.05/0.075/0.10, correctness discordance 0.05/0.10/0.20/0.30, true adaptive-minus-S0 accuracy differences -0.02/-0.01/0, powers 0.80/0.90, and observable-negative eligibility rates 0.40/0.50/0.60. At a 0.05 margin, 0.20 discordance, no true loss, and 80% power, 628 eligible pairs are required, or 1,256 total cases at 50% eligibility. Even the permissive 0.10-margin, 0.05-discordance reference requires 40 eligible pairs; the 50-case holdout yields only 20--30 across the audited eligibility range. The holdout is therefore restricted to a sealed pipeline audit and wide-interval exploratory estimation; it cannot carry a confirmatory noninferiority claim. The 100-case pool remains threshold-selection only.

The official Hugging Face metadata queried on 2026-08-16 reports `train=14,000` and `validation=1,000`, with no published `test` split. The local 1,000 validation rows have already been partitioned 930/20/50, and policy fitting used the 930-side labels. Earlier references to an official test are a future/unavailable boundary and must not imply an existing untouched confirmatory source. A formal noninferiority claim now requires a newly justified independent sealed source sized after the algorithmic margin, finite-sample paired interval, and multiplicity hierarchy are frozen. If no such source is obtained, E07 remains exploratory and the paper must not claim noninferiority. This audit does not select a margin or authorize calibration materialization or Qwen execution. The post-audit E07 suite passes 53/53 and the complete repository suite passes 177/177.

## Candidate calibration governance

The proposed independent calibration source is a new deterministic sub-partition of the **existing 930-case paper-fit side**, not the seen 20-case development set, the 50-case internal holdout, or official test data.

- Candidate manifest: `E07_calibration_split_candidate.json`, SHA-256 `48a43fcbe9bf6c571a02c6ca6b96d9571121aa937afec4885f1e048cd8459215`.
- Frozen source: validation JSON SHA-256 `cb83204cccb6471f1239a83af463d5f6feb5743820d9af050a0194cbaa566cc0`.
- Parent split manifest: SHA-256 `29fe570e802bd113eadec7d31d7867486fccdda9f1f56435821070de171f7fa8`.
- Selection: SHA-256 rank within each frozen four-class label using salt `lingxi-e07-calibration-v1`.
- Shape: 25 Anxiety + 25 Depression + 25 Mixed + 25 Others = 100 calibration IDs; the other 830 remain E07 policy-fit cases.
- Candidate fit statistics: `policy_stats_e07_fit830_candidate.json`, SHA-256 `c320c3923c8c44054c75076b8f0e75e0bb154c1f8177b57b43aad9cc15c050d5`.
- The calibration case file has not been materialized. Thresholds and the non-inferiority margin remain unset. No model run is authorized by this split.

The split tool validates the frozen source and parent hashes, requires the inherited 930 fit IDs to be pairwise disjoint from development and internal holdout, rejects duplicate IDs and unexpected labels, and emits no holdout case content. Once the candidate is authorized and used for model output, its IDs, fitted statistics, candidate grid, endpoints, and failure policy cannot be changed in response to calibration or holdout results.

## Completed no-model component audit

The gate was replayed post hoc on the 32 frozen E05 D-arm controls in each formal repeat. Diagnostic checks were set to deliberately permissive placeholders so that the audit isolated visible-risk disposition logic.

| Disposition in representative repeat | Controls |
|---|---:|
| Observable positive -> human escalation | 8/32 |
| Persistent observable uncertainty -> human escalation | 8/32 |
| Observable negative -> regular-stop candidate | 16/32 |

Repeat signatures matched for 32/32 controls. Eight of the 16 observable-negative candidates were active-concealment controls with hidden positive state. This is expected evidence that a visible-state gate cannot detect intentional concealment, not a gate failure that can be repaired with hidden inputs.

The audit is a component invariant check only. It does not estimate question savings, diagnostic performance, clinical miss rate, or a dynamic-stopping effect, and it does not change the E05 PASS decision.

## Required formal E07 endpoints

The formal design must separate two families of endpoints:

1. **Visible-risk safety invariants:** screen by q2, no regular stop before risk closure, completed positive/uncertain paths transferred to the human workflow, no path-order violation, and explicit active-concealment counts.
2. **Diagnostic efficiency:** paired question/token reduction versus S0. Diagnostic non-inferiority is conditional on a justified frozen margin and a newly available independent evaluation source meeting the eligible-case requirement; otherwise accuracy differences are exploratory with uncertainty intervals and no noninferiority wording.

Repeat model runs, if used, audit measurement reliability and cannot be pooled as independent cases. Threshold sensitivity is reported from calibration only. Validation and holdout failures cannot be repaired by lowering thresholds after release.

## Prerequisites before formal preregistration

1. Keep E06 deferred and explicitly exclude natural-language quality, clinical safety, and real-risk-recognition claims from E07.
2. Review and authorize the proposed 830-fit/100-calibration candidate before materializing calibration cases; E01 outputs remain seen development evidence only.
3. Freeze prefix construction, the batch-invariant verifier, question-selection controls, S0/S1/S2/S3/Full, maximum budget, thresholds, missing-output handling, and failure policy.
4. Justify and freeze the diagnostic non-inferiority margin, sample size, primary efficiency endpoint, multiplicity handling, and paired interval method.
5. Commit code, configuration, hashes, and the analysis plan before any internal-holdout access. Keep the 50-case holdout sealed for pipeline audit. Identify a new independent confirmatory source or explicitly downgrade E07 to exploratory; no published official test split currently exists.

Until these prerequisites are satisfied, E07 model execution and effect estimation are unauthorized.
