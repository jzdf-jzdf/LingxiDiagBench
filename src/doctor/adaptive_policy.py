"""Transparent adaptive topic selection for the LingxiDiagBench smoke study.

The policy uses a Bernoulli naive-Bayes model fitted outside the evaluation
cases.  It deliberately operates on auditable topic IDs rather than asking an
LLM to choose the next topic.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Dict, Iterable, Mapping, Optional, Tuple


TOPICS: Dict[str, Dict[str, object]] = {
    "psychosis": {
        "label": "幻觉、妄想和思维紊乱",
        "keywords": ["幻听", "幻觉", "妄想", "被害", "监视", "跟踪", "议论", "声音", "思维混乱"],
    },
    "mania": {
        "label": "情绪高涨、精力增多和冲动行为",
        "keywords": ["躁狂", "情绪高涨", "精力充沛", "话多", "兴奋", "冲动消费", "睡眠需求减少"],
    },
    "depression": {
        "label": "情绪低落、兴趣和精力变化",
        "keywords": ["抑郁", "情绪低落", "兴趣减退", "不开心", "无助", "绝望", "精力下降", "不想动"],
    },
    "anxiety": {
        "label": "紧张、担忧和惊恐体验",
        "keywords": ["焦虑", "紧张", "担心", "害怕", "惊恐", "心慌", "坐立不安", "恐惧"],
    },
    "compulsion": {
        "label": "反复念头和强迫行为",
        "keywords": ["强迫", "反复检查", "反复洗", "控制不住", "仪式", "念头反复"],
    },
    "stress_trauma": {
        "label": "近期应激事件和创伤反应",
        "keywords": ["应激", "创伤", "分手", "去世", "事故", "受伤", "闪回", "回避", "刺激"],
    },
    "somatic": {
        "label": "反复躯体不适及相关检查",
        "keywords": ["躯体", "疼痛", "头痛", "胸闷", "心悸", "胃", "身体不适", "检查正常"],
    },
    "sleep": {
        "label": "睡眠模式和日间影响",
        "keywords": ["失眠", "睡不着", "早醒", "多梦", "睡眠", "入睡困难", "夜醒"],
    },
    "child_behavior": {
        "label": "童年青少年期的行为、注意和情绪问题",
        "keywords": ["儿童", "青少年", "上学", "学习", "注意力", "多动", "抽动", "行为问题"],
    },
    "function": {
        "label": "症状对工作、学习和生活功能的影响",
        "keywords": ["影响工作", "影响学习", "不能工作", "不能上学", "日常生活", "功能受损", "请假"],
    },
    "course_history": {
        "label": "起病时间、病程、既往发作和治疗",
        "keywords": ["持续", "开始", "病程", "既往", "以前", "治疗", "服药", "住院", "复发"],
    },
    "risk": {
        "label": "自杀、自伤或伤害他人的想法与行为",
        "keywords": ["自杀", "自伤", "伤害自己", "不想活", "活着没意思", "轻生", "伤人", "杀人"],
    },
}

RISK_WARNING_PATTERNS = (
    "绝望", "无望", "活着没意思", "不想活", "死了算了", "自杀", "轻生",
    "自伤", "割腕", "伤害自己", "伤人", "杀人", "既往自伤",
)


def normalize_label(sample: Mapping[str, object]) -> str:
    labels = sample.get("icd_clf_label") or []
    if isinstance(labels, str):
        labels = [labels]
    known = {"F20", "F31", "F32", "F39", "F41", "F42", "F43", "F45", "F51", "F98", "Z71"}
    for label in labels:
        if str(label) in known:
            return str(label)
    return "Others"


def sample_text(sample: Mapping[str, object]) -> str:
    fields = (
        "ChiefComplaint", "PresentIllnessHistory", "PersonalHistory",
        "FamilyHistory", "ImportantRelevantPhysicalIllnessHistory",
    )
    return "\n".join(str(sample.get(field) or "") for field in fields)


def topic_present(topic_id: str, text: str) -> bool:
    return any(keyword in text for keyword in TOPICS[topic_id]["keywords"])


def fit_statistics(samples: Iterable[Mapping[str, object]], alpha: float = 1.0) -> dict:
    samples = list(samples)
    labels = sorted({normalize_label(sample) for sample in samples})
    label_counts = {label: 0 for label in labels}
    positive_counts = {topic: {label: 0 for label in labels} for topic in TOPICS}
    for sample in samples:
        label = normalize_label(sample)
        label_counts[label] += 1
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
        "schema_version": 1,
        "alpha": alpha,
        "training_samples": total,
        "labels": labels,
        "label_counts": label_counts,
        "priors": priors,
        "likelihoods": likelihoods,
        "topics": TOPICS,
    }


def entropy(distribution: Mapping[str, float]) -> float:
    return -sum(p * math.log2(p) for p in distribution.values() if p > 0)


class AdaptivePolicy:
    """Naive-Bayes posterior, expected information gain and risk override."""

    def __init__(
        self,
        statistics: Mapping[str, object],
        risk_override: bool = False,
        min_questions: int = 3,
        confidence_threshold: float = 0.85,
        min_information_gain: float = 0.02,
    ) -> None:
        self.statistics = statistics
        self.risk_override = risk_override
        self.min_questions = min_questions
        self.confidence_threshold = confidence_threshold
        self.min_information_gain = min_information_gain
        self.evidence: Dict[str, bool] = {}
        self.last_topic: Optional[str] = None
        self.risk_screened = False
        self.risk_triggered = False

    @classmethod
    def from_file(cls, path: Path, **kwargs) -> "AdaptivePolicy":
        with path.open(encoding="utf-8") as handle:
            return cls(json.load(handle), **kwargs)

    def observe(self, response: str) -> None:
        if not self.last_topic:
            return
        present = topic_present(self.last_topic, response)
        self.evidence[self.last_topic] = present
        if self.last_topic == "risk":
            self.risk_screened = True
        if any(pattern in response for pattern in RISK_WARNING_PATTERNS):
            self.risk_triggered = True

    def posterior(self, extra: Optional[Tuple[str, bool]] = None) -> Dict[str, float]:
        priors = self.statistics["priors"]
        likelihoods = self.statistics["likelihoods"]
        evidence = dict(self.evidence)
        if extra is not None:
            evidence[extra[0]] = extra[1]
        log_probs: Dict[str, float] = {}
        for label, prior in priors.items():
            value = math.log(max(float(prior), 1e-12))
            for topic, present in evidence.items():
                probability = float(likelihoods[topic][label])
                value += math.log(max(probability if present else 1 - probability, 1e-12))
            log_probs[label] = value
        peak = max(log_probs.values())
        weights = {label: math.exp(value - peak) for label, value in log_probs.items()}
        normalizer = sum(weights.values())
        return {label: value / normalizer for label, value in weights.items()}

    def information_gain(self, topic: str) -> float:
        posterior = self.posterior()
        likelihoods = self.statistics["likelihoods"][topic]
        p_positive = sum(posterior[label] * float(likelihoods[label]) for label in posterior)
        positive_entropy = entropy(self.posterior((topic, True)))
        negative_entropy = entropy(self.posterior((topic, False)))
        return entropy(posterior) - (
            p_positive * positive_entropy + (1 - p_positive) * negative_entropy
        )

    def select(self) -> Tuple[Optional[str], dict]:
        candidates = [topic for topic in TOPICS if topic not in self.evidence]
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
            "questions_observed": len(self.evidence),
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
            len(self.evidence) >= self.min_questions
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


def normalize_question(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL)
    text = re.sub(r"^(医生|问题)\s*[：:]\s*", "", text.strip())
    return text.strip().splitlines()[0] if text.strip() else ""
