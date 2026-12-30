"""Shared shape and helpers for every link signal."""

from __future__ import annotations

from dataclasses import dataclass

STATUS_OK = "ok"
STATUS_FLAGGED = "flagged"
STATUS_UNAVAILABLE = "unavailable"

SEVERITY_INFO = "info"
SEVERITY_WARNING = "warning"
SEVERITY_CRITICAL = "critical"


@dataclass(frozen=True)
class SignalResult:
    """The same result shape for every signal, so new signals drop in easily."""

    name: str
    status: str
    score: float
    reason: str
    detail: str = ""
    severity: str = SEVERITY_INFO

    @property
    def flagged(self) -> bool:
        return self.status == STATUS_FLAGGED

    @property
    def available(self) -> bool:
        return self.status != STATUS_UNAVAILABLE


def ok(name: str, reason: str, detail: str = "", score: float = 0.0) -> SignalResult:
    return SignalResult(
        name=name,
        status=STATUS_OK,
        score=max(0.0, min(1.0, score)),
        reason=reason,
        detail=detail,
        severity=SEVERITY_INFO,
    )


def flagged(
    name: str,
    reason: str,
    score: float,
    detail: str = "",
    severity: str = SEVERITY_CRITICAL,
) -> SignalResult:
    return SignalResult(
        name=name,
        status=STATUS_FLAGGED,
        score=max(0.0, min(1.0, score)),
        reason=reason,
        detail=detail,
        severity=severity,
    )


def unavailable(name: str, reason: str, detail: str = "") -> SignalResult:
    return SignalResult(
        name=name,
        status=STATUS_UNAVAILABLE,
        score=0.0,
        reason=reason,
        detail=detail,
        severity=SEVERITY_WARNING,
    )
