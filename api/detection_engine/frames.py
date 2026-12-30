"""Compatibility frame interface for Detection Engine adapters."""

from api.media import (
    SampledFrame,
    SampledVideo,
    VideoFrameSamplingError,
    VideoMetadata,
    evenly_spaced_indices,
    is_valid_frame,
    sample_video_frames,
)


def preprocess_frame(frame_rgb, size: int = 256):
    """Resize and normalize a generic RGB uint8 frame."""
    import cv2
    import numpy as np

    if not is_valid_frame(frame_rgb):
        raise ValueError("frame_rgb must be a non-empty HxWx3 uint8 image")
    if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
        raise ValueError("size must be a positive integer")
    resized = cv2.resize(frame_rgb, (size, size), interpolation=cv2.INTER_CUBIC)
    resized = np.clip(resized, 0, 255)
    return (resized.astype(np.float32) / 127.5) - 1.0
