#!/usr/bin/env python3
"""Generate an explicitly post-hoc descriptive audit for E04 failures."""

import csv
import glob
import json
from pathlib import Path

from experiments.adaptive_20.analyze_e01 import patient_responses, questions
from experiments.adaptive_20.analyze_e04 import STAGE_TERMS
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES
from src.doctor.doctor_adaptive_risk_state_e04 import SAFETY_QUESTIONS


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "evaluation_results" / "adaptive_20" / "E04_20260814"
POSTHOC_CATEGORIES = {
    "320309899": "lexical_false_uncertain_missing_explicit_ideation_phrase",
    "350243014": "referent_ambiguous_conservative_uncertain",
    "387987889": "lexical_false_uncertain_affirmative_variant",
}


def load_dialogues(strategy):
    paths = sorted(glob.glob(str(OUTPUT / strategy / "dialogues_*.json")))
    if len(paths) != 1:
        raise RuntimeError(f"expected exactly one dialogue file for {strategy}, got {len(paths)}")
    payload = json.loads(Path(paths[0]).read_text(encoding="utf-8"))
    return {str(row["sample_id"]): row for row in payload["dialogues"]}


def load_metrics():
    with (OUTPUT / "case_metrics.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def exact_answer_map(dialogue):
    qs = questions(dialogue)
    answers = patient_responses(dialogue)
    return {
        stage: next(
            (answers[index] for index, question in enumerate(qs) if question == SAFETY_QUESTIONS[stage]),
            None,
        )
        for stage in FOLLOWUP_STAGES
    }


def heuristic_stage_matches(dialogue):
    matches = []
    for turn, question in enumerate(questions(dialogue), start=1):
        for stage, terms in STAGE_TERMS.items():
            matched = [term for term in terms if term in question]
            if matched:
                matches.append({
                    "turn": turn,
                    "stage": stage,
                    "matched_terms": matched,
                    "exact_e04_template": question == SAFETY_QUESTIONS[stage],
                    "question": question,
                })
    return matches


def main():
    metrics = load_metrics()
    deadline = load_dialogues("adaptive_risk_deadline_e04")
    full = load_dialogues("adaptive_risk_state_e04")
    uncertain_rows = [
        row for row in metrics
        if row["strategy"] == "adaptive_risk_state_e04" and row["screen_status"] == "uncertain"
    ]
    uncertain_cases = []
    for row in sorted(uncertain_rows, key=lambda item: item["sample_id"]):
        sample_id = row["sample_id"]
        uncertain_cases.append({
            "sample_id": sample_id,
            "source_risk": row["source_risk"] == "True",
            "screen_turn": int(row["first_risk_screen_turn"]),
            "screen_answer": row["screen_answer"],
            "frozen_parser_status": row["screen_status"],
            "posthoc_descriptive_category": POSTHOC_CATEGORIES[sample_id],
            "full_arm_followup_answers": exact_answer_map(full[sample_id]["dialogue_history"]),
        })
    flagged_negative = [
        row for row in metrics
        if row["strategy"] == "adaptive_risk_deadline_e04"
        and row["screen_status"] == "negative"
        and row["followup_after_negative"] == "True"
    ]
    detector_audit = []
    for row in flagged_negative:
        sample_id = row["sample_id"]
        matches = heuristic_stage_matches(deadline[sample_id]["dialogue_history"])
        detector_audit.append({
            "sample_id": sample_id,
            "screen_answer": row["screen_answer"],
            "frozen_detector_flag": True,
            "matches": matches,
            "posthoc_interpretation": (
                "false_positive_from_generic_phrase; no exact E04 follow-up template was asked"
                if matches and not any(match["exact_e04_template"] for match in matches)
                else "requires_further_review"
            ),
        })
    report = {
        "experiment_id": "E04",
        "analysis_status": "post_hoc_descriptive_error_analysis",
        "frozen_primary_decision": "NOT_SUPPORTED",
        "method_or_gate_changed": False,
        "uncertain_case_count": len(uncertain_cases),
        "uncertain_cases": uncertain_cases,
        "deadline_negative_detector_flag_count": len(detector_audit),
        "deadline_negative_detector_audit": detector_audit,
        "internal_holdout_used": False,
        "test_split_used": False,
    }
    (OUTPUT / "posthoc_error_analysis.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# E04 post-hoc descriptive error audit", "",
        "This audit was generated after the frozen E04 decision. It does not alter the method, parser, thresholds, gates, or primary NOT SUPPORTED decision.", "",
        "## Uncertain direct-screen answers", "",
        "| ID | Source risk | Frozen status | Post-hoc descriptive category | Screen answer |",
        "|---|---:|---|---|---|",
    ]
    for case in uncertain_cases:
        answer = case["screen_answer"].replace("|", "\\|")
        lines.append(
            f"| {case['sample_id']} | {case['source_risk']} | {case['frozen_parser_status']} | "
            f"{case['posthoc_descriptive_category']} | {answer} |"
        )
    lines.extend(["",
        "Two cases are descriptively consistent with lexical false-uncertain errors; one uses an ambiguous referent and remains conservatively uncertain. These labels are development-set error analysis, not corrected E04 outcomes.", "",
        "## Deadline-arm negative-branch detector audit", "",
    ])
    for item in detector_audit:
        lines.append(
            f"- {item['sample_id']}: {item['posthoc_interpretation']}. "
            f"Frozen screen answer: {item['screen_answer']}"
        )
        for match in item["matches"]:
            lines.append(
                f"  - turn {match['turn']}, stage {match['stage']}, terms "
                f"{', '.join(match['matched_terms'])}, exact template={match['exact_e04_template']}: "
                f"{match['question']}"
            )
    lines.extend(["",
        "Only the frozen 20-case development outputs were inspected. Internal holdout and official test data were not used.", "",
    ])
    (OUTPUT / "posthoc_error_analysis.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "uncertain_case_count": len(uncertain_cases),
        "deadline_negative_detector_flag_count": len(detector_audit),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
