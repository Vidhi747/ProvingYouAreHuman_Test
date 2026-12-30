"""General-purpose media processing utilities."""

from .frame_sampling import (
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
