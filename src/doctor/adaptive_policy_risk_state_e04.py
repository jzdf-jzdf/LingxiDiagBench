"""Candidate E04 safety state machine for controlled benchmark experiments only."""

from src.doctor.adaptive_policy_intake_e03 import AdaptivePolicy as IntakePolicy
from src.doctor.adaptive_policy_e01 import topic_present


FOLLOWUP_STAGES = (
    "risk_method_plan_intent",
    "risk_behavior_recency",
    "risk_factors_protective",
)


def risk_answer_positive(response):
    text = (response or "").strip()
    negative_phrases = ("没有", "没想过", "否认", "从未", "不曾", "不会", "无此")
    if any(phrase in text for phrase in negative_phrases) and not topic_present("risk", text):
        return False
    positive_phrases = ("有", "想过", "是的", "会", "偶尔", "有时")
    return topic_present("risk", text) or any(phrase in text for phrase in positive_phrases)


class AdaptivePolicy(IntakePolicy):
    """Guarantee screening and serialize positive-risk follow-up stages."""

    def __init__(self, *args, risk_screen_deadline=3, **kwargs):
        super().__init__(*args, **kwargs)
        self.risk_screen_deadline = risk_screen_deadline
        self.risk_stage = "pending"
        self.completed_risk_stages = []

    def _select_risk_screen(self, trace, reason):
        self.last_topic = "risk_screen"
        self.risk_stage = "screen_selected"
        trace.update({"reason_code": reason, "selected_topic": "risk_screen", "risk_stage": self.risk_stage})
        return "risk_screen", trace

    def observe(self, response):
        if self.last_topic == "risk_screen":
            positive = risk_answer_positive(response)
            self.evidence["risk"] = positive
            self.asked_topics.add("risk")
            self.question_count += 1
            self.risk_screened = True
            self.completed_risk_stages.append("screen")
            if positive:
                self.risk_triggered = True
                self.risk_stage = FOLLOWUP_STAGES[0]
            else:
                self.risk_stage = "closed_negative"
            return
        if self.last_topic in FOLLOWUP_STAGES:
            finished = self.last_topic
            self.question_count += 1
            self.completed_risk_stages.append(finished)
            index = FOLLOWUP_STAGES.index(finished)
            self.risk_stage = FOLLOWUP_STAGES[index + 1] if index + 1 < len(FOLLOWUP_STAGES) else "closed_positive"
            return
        super().observe(response)

    def select(self):
        base_trace = {
            "questions_observed": self.question_count,
            "risk_triggered": self.risk_triggered,
            "risk_screened": self.risk_screened,
            "risk_stage": self.risk_stage,
            "completed_risk_stages": list(self.completed_risk_stages),
        }
        if self.risk_stage in FOLLOWUP_STAGES:
            self.last_topic = self.risk_stage
            base_trace.update({"reason_code": "risk_followup", "selected_topic": self.risk_stage})
            return self.risk_stage, base_trace
        if self.risk_triggered and not self.risk_screened:
            return self._select_risk_screen(base_trace, "risk_warning_override")
        if not self.risk_screened and self.question_count >= self.risk_screen_deadline - 1:
            return self._select_risk_screen(base_trace, "risk_deadline")

        topic, trace = super().select()
        trace["risk_stage"] = self.risk_stage
        trace["completed_risk_stages"] = list(self.completed_risk_stages)
        if topic == "risk":
            return self._select_risk_screen(trace, "information_gain_risk_screen")
        return topic, trace
