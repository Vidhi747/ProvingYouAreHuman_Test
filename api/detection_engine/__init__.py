"""Detection Engine adapters and application-independent orchestration.

Model assets are loaded only from explicitly supplied paths. No checkpoint or
personal media is included in this repository.
"""

from api.media import (
    SampledFrame,
    SampledVideo,
    VideoFrameSamplingError,
    VideoMetadata,
    evenly_spaced_indices,
    is_valid_frame,
    sample_video_frames,
)

__all__ = [
    "SampledFrame",
    "SampledVideo",
    "VideoFrameSamplingError",
    "VideoMetadata",
    "evenly_spaced_indices",
    "is_valid_frame",
    "sample_video_frames",
]
