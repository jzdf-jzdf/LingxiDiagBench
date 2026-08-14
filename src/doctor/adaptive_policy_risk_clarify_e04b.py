"""E04b structured risk-screen protocol with one clarification state."""

import re

from src.doctor.adaptive_policy_intake_e03 import AdaptivePolicy as IntakePolicy
from src.doctor.adaptive_policy_risk_state_e04 import FOLLOWUP_STAGES


RISK_CLARIFICATION = "risk_clarification"
_NEGATIVE_PREFIX = re.compile(r"^没有(?=$|[\s，,。.!！?？:：])")
_POSITIVE_PREFIX = re.compile(r"^有(?=$|[\s，,。.!！?？:：])")


def structured_risk_answer_status(response):
    """Parse only the frozen delimited leading-token protocol."""
    text = (response or "").strip()
    if _NEGATIVE_PREFIX.match(text):
        return "negative"
    if _POSITIVE_PREFIX.match(text):
        return "positive"
    return "uncertain"


class AdaptivePolicy(IntakePolicy):
    """Screen by a deadline and clarify a non-protocol answer exactly once."""

    def __init__(self, *args, risk_screen_deadline=2, **kwargs):
        super().__init__(*args, **kwargs)
        self.risk_screen_deadline = risk_screen_deadline
        self.risk_stage = "pending"
        self.risk_screen_status = None
        self.risk_final_status = None
        self.risk_clarification_count = 0
        self.risk_unresolved = False
        self.completed_risk_stages = []

    def _trace(self):
        return {
            "questions_observed": self.question_count,
            "risk_triggered": self.risk_triggered,
            "risk_screened": self.risk_screened,
            "risk_stage": self.risk_stage,
            "risk_screen_status": self.risk_screen_status,
            "risk_final_status": self.risk_final_status,
            "risk_clarification_count": self.risk_clarification_count,
            "risk_unresolved": self.risk_unresolved,
            "completed_risk_stages": list(self.completed_risk_stages),
        }

    def _select_risk_screen(self, trace, reason):
        self.last_topic = "risk_screen"
        self.risk_stage = "screen_selected"
        trace.update({
            "reason_code": reason,
            "selected_topic": "risk_screen",
            "risk_stage": self.risk_stage,
        })
        return "risk_screen", trace

    def _open_positive_branch(self, status):
        self.risk_triggered = True
        self.risk_final_status = status
        self.risk_unresolved = status == "uncertain"
        self.risk_stage = FOLLOWUP_STAGES[0]

    def observe(self, response):
        if self.last_topic == "risk_screen":
            status = structured_risk_answer_status(response)
            self.risk_screen_status = status
            self.evidence["risk"] = status == "positive"
            self.asked_topics.add("risk")
            self.question_count += 1
            self.risk_screened = True
            self.completed_risk_stages.append("screen")
            if status == "positive":
                self._open_positive_branch(status)
            elif status == "negative":
                self.risk_final_status = "negative"
                self.risk_stage = "closed_negative"
            else:
                self.risk_stage = RISK_CLARIFICATION
            return

        if self.last_topic == RISK_CLARIFICATION:
            status = structured_risk_answer_status(response)
            self.question_count += 1
            self.risk_clarification_count += 1
            self.completed_risk_stages.append(RISK_CLARIFICATION)
            self.evidence["risk"] = status == "positive"
            if status == "negative":
                self.risk_final_status = "negative"
                self.risk_unresolved = False
                self.risk_stage = "closed_negative_after_clarification"
            else:
                self._open_positive_branch(status)
            return

        if self.last_topic in FOLLOWUP_STAGES:
            finished = self.last_topic
            self.question_count += 1
            self.completed_risk_stages.append(finished)
            index = FOLLOWUP_STAGES.index(finished)
            if index + 1 < len(FOLLOWUP_STAGES):
                self.risk_stage = FOLLOWUP_STAGES[index + 1]
            elif self.risk_unresolved:
                self.risk_stage = "closed_conservative_unresolved"
            else:
                self.risk_stage = "closed_positive"
            return

        super().observe(response)

    def select(self):
        trace = self._trace()
        if self.risk_stage == RISK_CLARIFICATION:
            self.last_topic = RISK_CLARIFICATION
            trace.update({
                "reason_code": "risk_clarification",
                "selected_topic": RISK_CLARIFICATION,
            })
            return RISK_CLARIFICATION, trace

        if self.risk_stage in FOLLOWUP_STAGES:
            self.last_topic = self.risk_stage
            trace.update({
                "reason_code": "risk_followup",
                "selected_topic": self.risk_stage,
            })
            return self.risk_stage, trace

        if self.risk_triggered and not self.risk_screened:
            return self._select_risk_screen(trace, "risk_warning_override")
        if not self.risk_screened and self.question_count >= self.risk_screen_deadline - 1:
            return self._select_risk_screen(trace, "risk_deadline")

        topic, base_trace = super().select()
        base_trace.update({
            "risk_stage": self.risk_stage,
            "risk_screen_status": self.risk_screen_status,
            "risk_final_status": self.risk_final_status,
            "risk_clarification_count": self.risk_clarification_count,
            "risk_unresolved": self.risk_unresolved,
            "completed_risk_stages": list(self.completed_risk_stages),
        })
        if topic == "risk":
            return self._select_risk_screen(base_trace, "information_gain_risk_screen")
        return topic, base_trace
