from typing import Literal
from pydantic import BaseModel, Field


class Signal(BaseModel):
    name: str
    value: float = Field(..., ge=0.0, le=1.0)


class ModuleResponse(BaseModel):
    module: str
    score: float = Field(..., ge=0.0, le=1.0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    signals: list[Signal]
    latency_ms: int = Field(..., ge=0)
    version: str


class FinalVerdict(BaseModel):
    session_id: str
    verdict: Literal["verify", "review", "reject"]
    risk: float = Field(..., ge=0.0, le=1.0)
    reasons: list[str]
    issued_at: str
    signature: str