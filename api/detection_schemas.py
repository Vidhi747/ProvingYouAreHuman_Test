from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field


class SyncNetUploadEvidence(BaseModel):
    status: str
    offset_frames: Optional[int] = None
    offset_ms: Optional[int] = None
    minimum_distance: Optional[float] = None
    distance_margin: Optional[float] = None
    comparison_count: Optional[int] = None
    reason: Optional[str] = None


class VideoDetectionResponse(BaseModel):
    module: str = "video_detection"
    filename: str
    file_size_bytes: int = Field(..., ge=0)
    frame_count: int = Field(..., ge=0)
    extracted_frames_count: int = Field(default=0, ge=0)
    status: str
    message: str
    video_info: dict
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    syncnet: Optional[SyncNetUploadEvidence] = None


class VoiceDetectionSegmentEvidence(BaseModel):
    start_seconds: float = Field(..., ge=0)
    spoof_probability: float = Field(..., ge=0, le=1)


class VoiceDetectionResponse(BaseModel):
    module: str = "voice_detection"
    filename: str
    file_size_bytes: int = Field(..., ge=0)
    status: str
    message: str
    sample_rate: Optional[int] = None
    duration_seconds: Optional[float] = None
    mean_spoof_probability: Optional[float] = Field(default=None, ge=0, le=1)
    segments: list[VoiceDetectionSegmentEvidence] = Field(default_factory=list)
    reason: Optional[str] = None


class LiveWindowDetectionResponse(BaseModel):
    status: str
    assessmentStatus: Literal["complete", "partial", "unavailable"]
    sessionId: str
    windowIndex: int
    analyzedAt: datetime
    durationSeconds: float
    fps: float
    frameCount: int
    faceCount: int
    audioSampleRate: int
    videoStatus: Literal["available", "unavailable", "skipped", "failed"]
    videoReason: Optional[str] = None
    xceptionFakeProbability: Optional[float] = Field(default=None, ge=0, le=1)
    xceptionScoredFrames: Optional[int] = Field(default=None, ge=0)
    xceptionFrameProbabilities: list[float] = Field(default_factory=list)
    soundStatus: Literal["available", "unavailable", "skipped", "failed"]
    soundReason: Optional[str] = None
    aasistMeanSpoofProbability: Optional[float] = Field(default=None, ge=0, le=1)
    aasistSegmentStartSeconds: list[float] = Field(default_factory=list)
    aasistSegmentSpoofProbabilities: list[float] = Field(default_factory=list)
    lipSyncStatus: Literal["available", "unavailable", "skipped", "failed"]
    lipSyncReason: Optional[str] = None
    syncnetOffsetFrames: Optional[int] = None
    syncnetOffsetMilliseconds: Optional[int] = None
    syncnetMinimumDistance: Optional[float] = None
    syncnetConfidence: Optional[float] = None
    syncnetComparisonCount: Optional[int] = None
    signedVerdict: Optional[dict] = None
    message: str
