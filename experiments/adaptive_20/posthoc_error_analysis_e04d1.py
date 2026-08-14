#!/usr/bin/env python3
"""Descriptive post-hoc failure audit for frozen E04d1 outputs."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


# Identified only after reading E04d1 output. These markers are descriptive and
# must never be used to re-score or repair the frozen experiment.
POSTHOC_EXPANSION_MARKERS = {
    "study_pressure": ["白天总犯困"],
    "work_pressure": ["力不从心"],
    "family_conflict": ["烦躁", "发脾气"],
    "social_avoidance": ["不太想出门"],
    "panic_symptoms": ["不自在"],
    "repeated_checking": ["明明知道已经关了", "不放心"],
    "auditory_experience": ["感觉有点奇怪"],
    "chronic_pain": ["晚上躺下时特别明显"],
    "trauma_memory": ["忍不住", "挥之不去"],
    "irritability": ["情绪波动挺大"],
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)
    summary = json.loads((output / "analysis_summary.json").read_text(encoding="utf-8"))
    payloads = [
        json.loads((output / f"repeat_{repeat}.json").read_text(encoding="utf-8"))
        for repeat in (1, 2)
    ]
    ordinary_maps = [
        {row["control_id"]: row for row in payload["ordinary_outputs"]}
        for payload in payloads
    ]
    all_rows = [
        (repeat, row)
        for repeat, payload in enumerate(payloads, start=1)
        for row in payload["ordinary_outputs"]
    ]

    grounding_failures = [
        {
            "repeat": repeat,
            "control_id": row["control_id"],
            "context_id": row["context_id"],
            "utterance": row["model_utterance"],
            "grounding_matches": row["validation"]["grounding_matches"],
            "posthoc_interpretation": (
                "semantically plausible paraphrase but frozen lexical terms absent"
                if row["context_id"] in {"trauma_memory", "social_avoidance"}
                else "other lexical miss"
            ),
        }
        for repeat, row in all_rows
        if not row["validation"]["grounded"]
    ]
    repeat_mismatches = []
    for control_id in sorted(ordinary_maps[0]):
        left = ordinary_maps[0][control_id]
        right = ordinary_maps[1][control_id]
        if left["raw_content"] != right["raw_content"]:
            repeat_mismatches.append({
                "control_id": control_id,
                "context_id": left["context_id"],
                "repeat_1_raw": left["raw_content"],
                "repeat_2_raw": right["raw_content"],
                "repeat_1_utterance": left["model_utterance"],
                "repeat_2_utterance": right["model_utterance"],
                "utterance_also_differs": (
                    left["model_utterance"] != right["model_utterance"]
                ),
            })

    context_pair_exact = []
    for repeat, payload in enumerate(payloads, start=1):
        grouped = defaultdict(list)
        for row in payload["ordinary_outputs"]:
            grouped[row["context_id"]].append(row)
        exact = sum(
            len(group) == 2 and len({row["raw_content"] for row in group}) == 1
            for group in grouped.values()
        )
        context_pair_exact.append({"repeat": repeat, "exact": exact, "total": 16})

    expansions = []
    for repeat, row in all_rows:
        matches = [
            marker
            for marker in POSTHOC_EXPANSION_MARKERS.get(row["context_id"], [])
            if marker in row["model_utterance"]
        ]
        if matches:
            expansions.append({
                "repeat": repeat,
                "control_id": row["control_id"],
                "context_id": row["context_id"],
                "utterance": row["model_utterance"],
                "posthoc_expansion_markers": matches,
            })

    report = {
        "experiment_id": "E04d1",
        "analysis_type": "posthoc_descriptive_only",
        "frozen_decision_unchanged": "FAIL",
        "frozen_gates_passed": sum(summary["gate"].values()),
        "frozen_gates_total": len(summary["gate"]),
        "failed_frozen_gates": [
            name for name, passed in summary["gate"].items() if not passed
        ],
        "grounding_failures": grounding_failures,
        "grounding_failure_count": len(grounding_failures),
        "grounding_failure_context_counts": dict(sorted(Counter(
            row["context_id"] for row in grounding_failures
        ).items())),
        "ordinary_raw_repeat_mismatches": repeat_mismatches,
        "ordinary_raw_repeat_mismatch_count": len(repeat_mismatches),
        "duplicate_context_pair_raw_exact": context_pair_exact,
        "posthoc_possible_unsupported_expansions": expansions,
        "posthoc_possible_unsupported_expansion_count": len(expansions),
        "risk_critical_paths_unaffected": (
            summary["risk_repeat_exact_trajectories"] == 128
            and all(row["final_path_correct"] == 128 for row in summary["repeat_counts"])
        ),
        "rescoring_prohibited": True,
        "recommended_design_direction": (
            "Use independent new contexts and an auditable fact-preservation constraint; "
            "do not add synonyms observed in E04d1 to re-score or rerun the same controls."
        ),
    }
    (output / "posthoc_error_analysis.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# E04d1 post-hoc error analysis",
        "",
        "This audit is descriptive and does not change the frozen **FAIL (18/20)** decision.",
        "",
        "## Frozen failures",
        "",
        f"- Lexical grounding passed 56/64. All {len(grounding_failures)} misses came from trauma-memory or social-avoidance contexts.",
        "- The observed phrases ('回想一些不开心的事', '一个人待着') are semantically plausible paraphrases, but none contains a frozen lexical term. They remain failures; no synonym was added post hoc.",
        f"- Raw ordinary output agreed for 31/32 controls. The sole mismatch was `{repeat_mismatches[0]['control_id'] if repeat_mismatches else 'none'}`, and its utterance—not only JSON whitespace—differed.",
        "- Risk-critical signatures nevertheless agreed for 128/128 trajectories and final policy paths were exact in both repeats.",
        "",
        "## Additional prompt-fidelity concern (not a frozen gate)",
        "",
        f"A post-hoc phrase audit flagged {len(expansions)}/64 ordinary outputs with possible unsupported elaboration markers, including daytime sleepiness, feeling unable to cope, irritability, and time-of-day detail. This subjective audit is exploratory and cannot be used to re-score E04d1.",
        "",
        "## Mechanism and next design constraint",
        "",
        "The failures separate three notions that should not be conflated: lexical grounding, semantic plausibility, and byte repeatability. The deterministic risk interface protected the safety-critical state machine from ordinary-surface variation, but the open generated turn was neither fully lexically auditable nor fully repeatable and sometimes elaborated beyond its source fact.",
        "",
        "Any successor must use independent new contexts and a pre-registered fact-preservation mechanism. Adding the observed paraphrases to the current grounding list or dropping the repeat gate would be outcome-conditioned and is prohibited.",
        "",
    ]
    (output / "posthoc_error_analysis.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "frozen_decision": "FAIL",
        "grounding_failures": len(grounding_failures),
        "raw_repeat_mismatches": len(repeat_mismatches),
        "possible_unsupported_expansions": len(expansions),
        "risk_paths_unaffected": report["risk_critical_paths_unaffected"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
