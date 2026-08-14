"""Candidate E03 policy: seed transparent evidence from an open intake answer."""

from src.doctor.adaptive_policy import RISK_WARNING_PATTERNS, TOPICS
from src.doctor.adaptive_policy_e01 import (
    NEGATIONS,
    AdaptivePolicy as E01Policy,
    topic_present,
)


def risk_warning_present(text):
    for pattern in RISK_WARNING_PATTERNS:
        start = text.find(pattern)
        while start >= 0:
            prefix = text[max(0, start - 6):start]
            if not any(negation in prefix for negation in NEGATIONS):
                return True
            start = text.find(pattern, start + len(pattern))
    return False


class AdaptivePolicy(E01Policy):
    """Keep E01 NB/IG unchanged except for a patient-specific open intake step."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.open_intake_observed = False
        self.open_positive_topics = set()
        self.asked_topics = set()
        self.question_count = 0

    def observe_open_intake(self, response):
        """Record only explicitly present topics; absence is not negative evidence."""
        self.open_intake_observed = True
        self.question_count += 1
        for topic in TOPICS:
            if topic_present(topic, response):
                self.evidence[topic] = True
                self.open_positive_topics.add(topic)
                # A spontaneous warning is evidence, not a completed direct screen.
                if topic != "risk":
                    self.asked_topics.add(topic)
        if risk_warning_present(response):
            self.risk_triggered = True

    def observe(self, response):
        if not self.last_topic:
            return
        self.evidence[self.last_topic] = topic_present(self.last_topic, response)
        self.asked_topics.add(self.last_topic)
        self.question_count += 1
        if self.last_topic == "risk":
            self.risk_screened = True
        if risk_warning_present(response):
            self.risk_triggered = True

    def select(self):
        candidates = [topic for topic in TOPICS if topic not in self.asked_topics]
        posterior = self.posterior()
        confidence = max(posterior.values())
        ranked = sorted(
            ((topic, self.information_gain(topic)) for topic in candidates),
            key=lambda item: (-item[1], item[0]),
        )
        best_ig = ranked[0][1] if ranked else 0.0
        trace = {
            "posterior": posterior,
            "confidence": confidence,
            "best_information_gain": best_ig,
            "questions_observed": self.question_count,
            "positive_topics_from_open_intake": sorted(self.open_positive_topics),
            "risk_triggered": self.risk_triggered,
            "risk_screened": self.risk_screened,
        }
        if self.risk_override and self.risk_triggered and not self.risk_screened and "risk" in candidates:
            trace.update({"reason_code": "risk_override", "selected_topic": "risk"})
            self.last_topic = "risk"
            return "risk", trace
        if not candidates:
            trace["reason_code"] = "candidate_exhausted"
            return None, trace
        if (
            self.question_count >= self.min_questions
            and confidence >= self.confidence_threshold
            and best_ig < self.min_information_gain
            and (not self.risk_override or not self.risk_triggered or self.risk_screened)
        ):
            trace["reason_code"] = "confidence_and_low_gain"
            return None, trace
        topic = ranked[0][0]
        trace.update({"reason_code": "max_information_gain", "selected_topic": topic})
        self.last_topic = topic
        return topic, trace
