"""Combine signal results into one score, status and risk level.

Rules:
- A flagged signal is never averaged down. The combined score is at least the
  highest flagged signal, and a critical flag has a floor above the reject line.
- No signal can lower another signal.
- If a required signal is unavailable and nothing flags, the result is
  "unable to check" (a review, never a low risk and never verified).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from api.fusion import load_config as load_fusion_config
from api.messages_checker.signals.base import SEVERITY_CRITICAL, SignalResult

RISK_LEVELS = {"VERIFY": "LOW", "REVIEW": "MEDIUM", "REJECT": "HIGH"}


@dataclass
class Assessment:
    score: float
    unable: bool
    flagged: list[SignalResult] = field(default_factory=list)
    unavailable: list[SignalResult] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


def assess(results: list[SignalResult], config: dict) -> Assessment:
    flagged = [result for result in results if result.flagged]
    unavailable = [result for result in results if not result.available]
    available = [result for result in results if result.available]

    if flagged:
        score = max(result.score for result in flagged)
        if any(result.severity == SEVERITY_CRITICAL for result in flagged):
            score = max(score, float(config.get("critical_flag_floor", 0.72)))
        unable = False
    elif unavailable:
        score = float(config.get("unable_score", 0.5))
        unable = True
    else:
        score = max([result.score for result in available] + [0.0])
        unable = False

    reasons = [result.reason for result in flagged]
    reasons.extend(result.reason for result in unavailable)
    if not reasons:
        reasons = [result.reason for result in available]

    return Assessment(
        score=max(0.0, min(1.0, score)),
        unable=unable,
        flagged=flagged,
        unavailable=unavailable,
        reasons=reasons,
    )


def classify(score: float, unable: bool = False) -> tuple[str, str]:
    """Return (status, riskLevel) using the shared fusion thresholds."""
    if unable:
        return "REVIEW", RISK_LEVELS["REVIEW"]

    config = load_fusion_config()
    rounded = round(score, 2)
    if rounded < config["verify_max"]:
        status = "VERIFY"
    elif rounded <= config["reject_min"]:
        status = "REVIEW"
    else:
        status = "REJECT"
    return status, RISK_LEVELS[status]


def headline_for(status: str, unable: bool) -> str:
    if unable:
        return "Unable to check this link."
    if status == "REJECT":
        return "High-risk link. Do not open it."
    if status == "REVIEW":
        return "Review this link before you open it."
    return "No known warning signs found."


def warning_for(status: str, unable: bool) -> str:
    if unable:
        return (
            "Unable to check this link because a signal is unavailable. "
            "Treat the link as untrusted."
        )
    if status == "REJECT":
        return "Warning: at least one signal flagged this link as high risk."
    if status == "REVIEW":
        return "Warning: at least one signal asks for review before you open this link."
    return "No known warning signs found. This is not a guarantee."
