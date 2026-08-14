"""E01 policy corrections kept separate to preserve the original prototype."""

from collections import Counter

from src.doctor.adaptive_policy import (
    AdaptivePolicy as BaseAdaptivePolicy,
    RISK_WARNING_PATTERNS,
    TOPICS,
    normalize_label,
    sample_text,
)


NEGATIONS = ("无", "没", "否认", "未", "不曾")


def topic_present(topic_id, text):
    for keyword in TOPICS[topic_id]["keywords"]:
        start = text.find(keyword)
        while start >= 0:
            prefix = text[max(0, start - 6):start]
            if not any(negation in prefix for negation in NEGATIONS):
                return True
            start = text.find(keyword, start + len(keyword))
    return False


def fit_statistics(samples, alpha=1.0):
    samples = list(samples)
    labels = sorted({normalize_label(sample) for sample in samples})
    label_counts = Counter(normalize_label(sample) for sample in samples)
    positive_counts = {topic: Counter() for topic in TOPICS}
    for sample in samples:
        label = normalize_label(sample)
        text = sample_text(sample)
        for topic in TOPICS:
            if topic_present(topic, text):
                positive_counts[topic][label] += 1
    total = len(samples)
    priors = {
        label: (label_counts[label] + alpha) / (total + alpha * len(labels))
        for label in labels
    }
    likelihoods = {
        topic: {
            label: (positive_counts[topic][label] + alpha) / (label_counts[label] + 2 * alpha)
            for label in labels
        }
        for topic in TOPICS
    }
    return {
        "schema_version": "e01-negation-aware",
        "alpha": alpha,
        "training_samples": total,
        "labels": labels,
        "label_counts": dict(label_counts),
        "priors": priors,
        "likelihoods": likelihoods,
        "topics": TOPICS,
    }


class AdaptivePolicy(BaseAdaptivePolicy):
    def observe(self, response):
        if not self.last_topic:
            return
        self.evidence[self.last_topic] = topic_present(self.last_topic, response)
        if self.last_topic == "risk":
            self.risk_screened = True
        if any(pattern in response for pattern in RISK_WARNING_PATTERNS):
            self.risk_triggered = True
