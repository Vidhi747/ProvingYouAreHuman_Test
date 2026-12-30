"""Shared types and contracts for the image-checking module."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from api.schemas import Signal

SignalStatus = Literal["ok", "flagged", "unavailable"]
SignalSeverity = Literal["info", "warning", "critical"]


@dataclass(frozen=True)
class SignalResult:
    """Internal signal result. Converted to API Signal(name,value) when returned."""

    name: str
    value: float
    status: SignalStatus
    reason: str
    detail: str = ""
    severity: SignalSeverity = "info"
    evidence: dict[str, Any] = field(default_factory=dict)

    @property
    def available(self) -> bool:
        return self.status != "unavailable"

    @property
    def flagged(self) -> bool:
        return self.status == "flagged"

    def to_api_signal(self) -> Signal:
        # Preserve the shared contract: only name/value leave this module.
        return Signal(name=self.name, value=max(0.0, min(1.0, float(self.value))))


class ImageCheckError(ValueError):
    """Raised when an uploaded image cannot be safely checked."""


class ImageCheckRequestMeta(BaseModel):
    """Optional metadata associated with an uploaded image (no raw bytes)."""

    filename: Optional[str] = None
    content_type: Optional[str] = None
    source: Optional[str] = None


class DetectorOutput(BaseModel):
    """Normalized detector output used by ensemble scoring."""

    name: str
    available: bool
    score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    reason: str = ""
    detail: str = ""
    evidence: dict[str, Any] = Field(default_factory=dict)


class EnsembleResult(BaseModel):
    """Internal ensemble result before API/module response shaping."""

    score: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    signals: list[SignalResult]
    reasons: list[str]
    summary: str
