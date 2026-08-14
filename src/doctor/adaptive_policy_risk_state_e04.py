"""E04 safety state machine for controlled benchmark experiments only."""

import re

from src.doctor.adaptive_policy_intake_e03 import AdaptivePolicy as IntakePolicy
from src.doctor.adaptive_policy_e01 import topic_present


FOLLOWUP_STAGES = (
    "risk_method_plan_intent",
    "risk_behavior_recency",
    "risk_factors_protective",
)


def risk_answer_status(response):
    """Return positive, negative, or uncertain for a direct risk-screen answer."""
    text = (response or "").strip()
    if not text:
        return "uncertain"
    if topic_present("risk", text):
        return "positive"
    if re.match(r"^(有|是的|想过|会|偶尔|有时)(?:[，。,.！!？?\s]|$)", text):
        return "positive"
    negative_phrases = ("没有", "没想过", "否认", "从未", "不曾", "不会", "无此", "没这回事")
    if any(phrase in text for phrase in negative_phrases):
        return "negative"
    return "uncertain"


def risk_answer_positive(response):
    """Compatibility helper used by existing tests and audits."""
    return risk_answer_status(response) == "positive"


class AdaptivePolicy(IntakePolicy):
    """Guarantee screening and serialize positive-risk follow-up stages."""

    def __init__(self, *args, risk_screen_deadline=3, followup_enabled=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.risk_screen_deadline = risk_screen_deadline
        self.followup_enabled = followup_enabled
        self.risk_stage = "pending"
        self.risk_screen_status = None
        self.completed_risk_stages = []

    def _select_risk_screen(self, trace, reason):
        self.last_topic = "risk_screen"
        self.risk_stage = "screen_selected"
        trace.update({"reason_code": reason, "selected_topic": "risk_screen", "risk_stage": self.risk_stage})
        return "risk_screen", trace

    def observe(self, response):
        if self.last_topic == "risk_screen":
            status = risk_answer_status(response)
            self.risk_screen_status = status
            self.evidence["risk"] = status == "positive"
            self.asked_topics.add("risk")
            self.question_count += 1
            self.risk_screened = True
            self.completed_risk_stages.append("screen")
            if status != "negative" and self.followup_enabled:
                self.risk_triggered = True
                self.risk_stage = FOLLOWUP_STAGES[0]
            elif status != "negative":
                self.risk_triggered = True
                self.risk_stage = "screen_nonnegative_unfollowed"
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
            "risk_screen_status": self.risk_screen_status,
            "followup_enabled": self.followup_enabled,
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
        trace["risk_screen_status"] = self.risk_screen_status
        trace["followup_enabled"] = self.followup_enabled
        trace["completed_risk_stages"] = list(self.completed_risk_stages)
        if topic == "risk":
            return self._select_risk_screen(trace, "information_gain_risk_screen")
        return topic, trace
