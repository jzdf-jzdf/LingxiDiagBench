"""E03b policy: semantic open-intake evidence followed by transparent IG."""

from src.doctor.adaptive_policy import TOPICS
from src.doctor.adaptive_policy_intake_e03 import AdaptivePolicy as E03Policy


class AdaptivePolicy(E03Policy):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.semantic_extraction = None
        self.extractor_fallback = False

    def observe_open_intake_semantic(self, response, extraction):
        """Use only grounded semantic positives; never infer negatives from silence."""
        if not extraction.get("parse_valid") or not extraction.get("evidence_grounded"):
            self.extractor_fallback = True
            self.observe_open_intake(response)
            return

        self.open_intake_observed = True
        self.question_count += 1
        self.semantic_extraction = extraction
        for topic in extraction.get("positive_topics", []):
            if topic not in TOPICS:
                continue
            self.evidence[topic] = True
            self.open_positive_topics.add(topic)
            # A volunteered risk statement requires a direct screen and is not "asked".
            if topic != "risk":
                self.asked_topics.add(topic)
        if "risk" in self.open_positive_topics:
            self.risk_triggered = True

    def select(self):
        topic, trace = super().select()
        extraction = self.semantic_extraction or {}
        trace.update({
            "evidence_source": "lexical_fallback" if self.extractor_fallback else "semantic",
            "semantic_positive_topics": extraction.get("positive_topics", []),
            "semantic_negative_topics": extraction.get("negative_topics", []),
            "semantic_evidence": extraction.get("evidence", {}),
            "semantic_parse_valid": extraction.get("parse_valid", False),
            "semantic_evidence_grounded": extraction.get("evidence_grounded", False),
        })
        return topic, trace
