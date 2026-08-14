"""Negation-aware E01 risk-constrained Doctor."""

from src.doctor.doctor_adaptive_ig_e01 import Doctor as InformationGainDoctor


class Doctor(InformationGainDoctor):
    risk_override = True
