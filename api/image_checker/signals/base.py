"""Signal result helpers for image forensic checks."""

from __future__ import annotations

from typing import Any

from api.image_checker.schemas import SignalResult


def ok(
    name: str,
    reason: str,
    *,
    value: float = 0.0,
    detail: str = "",
    severity: str = "info",
    evidence: dict[str, Any] | None = None,
) -> SignalResult:
    return SignalResult(
        name=name,
        value=max(0.0, min(1.0, float(value))),
        status="ok",
        reason=reason,
        detail=detail,
        severity=severity,  # type: ignore[arg-type]
        evidence=evidence or {},
    )


def flagged(
    name: str,
    reason: str,
    *,
    value: float,
    detail: str = "",
    severity: str = "warning",
    evidence: dict[str, Any] | None = None,
) -> SignalResult:
    return SignalResult(
        name=name,
        value=max(0.0, min(1.0, float(value))),
        status="flagged",
        reason=reason,
        detail=detail,
        severity=severity,  # type: ignore[arg-type]
        evidence=evidence or {},
    )


def unavailable(
    name: str,
    reason: str,
    *,
    detail: str = "",
    severity: str = "info",
    evidence: dict[str, Any] | None = None,
) -> SignalResult:
    # Unavailable signals are neutral and must not contribute fake evidence.
    return SignalResult(
        name=name,
        value=0.0,
        status="unavailable",
        reason=reason,
        detail=detail,
        severity=severity,  # type: ignore[arg-type]
        evidence=evidence or {},
    )
