"""Risk-constrained information-gain Doctor Agent."""

from src.doctor.doctor_adaptive_ig import Doctor as InformationGainDoctor


class Doctor(InformationGainDoctor):
    risk_override = True
