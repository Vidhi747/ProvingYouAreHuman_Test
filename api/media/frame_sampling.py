"""Sequential OpenCV frame sampling for backend media uploads."""

from dataclasses import dataclass
import logging
import math
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from numpy.typing import NDArray

logger = logging.getLogger(__name__)


class VideoFrameSamplingError(ValueError):
    """Raised when a video cannot provide decodable sample frames."""


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    source: str
    fps: Optional[float]
    width: int
    height: int
    frame_count: int
    duration_seconds: Optional[float]


@dataclass(frozen=True, slots=True)
class SampledFrame:
    frame_index: int
    timestamp_seconds: Optional[float]
    rgb: NDArray[np.uint8]


@dataclass(frozen=True, slots=True)
class SampledVideo:
    metadata: VideoMetadata
    frames: tuple[SampledFrame, ...]


def evenly_spaced_indices(frame_count: int, sample_count: int) -> list[int]:
    """Return at most sample_count unique, rounded indices spanning the video."""
    if isinstance(frame_count, bool) or not isinstance(frame_count, int) or frame_count < 0:
        raise ValueError("frame_count must be a non-negative integer")
    if isinstance(sample_count, bool) or not isinstance(sample_count, int) or sample_count <= 0:
        raise ValueError("sample_count must be a positive integer")

    count = min(frame_count, sample_count)
    if count == 0:
        return []
    if count == 1:
        return [0]
    return np.rint(np.linspace(0, frame_count - 1, num=count)).astype(np.int64).tolist()


def is_valid_frame(frame: object) -> bool:
    """Check that a decoded frame is a non-empty uint8 HxWx3 image."""
    return (
        isinstance(frame, np.ndarray)
        and frame.ndim == 3
        and frame.shape[0] > 0
        and frame.shape[1] > 0
        and frame.shape[2] == 3
        and frame.dtype == np.uint8
    )


def sample_video_frames(
    video_path: str | Path,
    sample_count: int = 30,
) -> SampledVideo:
    """Sample ordered RGB uint8 frames using one reliable two-pass decode."""
    if isinstance(sample_count, bool) or not isinstance(sample_count, int) or sample_count <= 0:
        raise ValueError("sample_count must be a positive integer")

    source = str(video_path)
    first = cv2.VideoCapture(source)
    try:
        if not first.isOpened():
            raise VideoFrameSamplingError(f"Unreadable video: {video_path}")

        reported = first.get(cv2.CAP_PROP_FRAME_COUNT)
        reported_count = _valid_reported_frame_count(reported)
        actual_count = 0
        first_frame_shape: tuple[int, int, int] | None = None
        while True:
            ok, frame = first.read()
            if not ok:
                break
            if first_frame_shape is None and is_valid_frame(frame):
                first_frame_shape = frame.shape
            actual_count += 1

        fps_value = first.get(cv2.CAP_PROP_FPS)
        width_value = first.get(cv2.CAP_PROP_FRAME_WIDTH)
        height_value = first.get(cv2.CAP_PROP_FRAME_HEIGHT)
    finally:
        first.release()

    if actual_count == 0:
        raise VideoFrameSamplingError(f"Video contains no decodable frames: {video_path}")
    if reported_count is None or reported_count != actual_count:
        logger.warning(
            "Using sequential frame count %d for %s (reported metadata: %r)",
            actual_count,
            video_path,
            reported,
        )

    fps = _positive_finite_float(fps_value)
    width = _positive_integral_dimension(width_value)
    height = _positive_integral_dimension(height_value)
    if first_frame_shape is not None:
        height = height or int(first_frame_shape[0])
        width = width or int(first_frame_shape[1])

    selected = set(evenly_spaced_indices(actual_count, sample_count))
    second = cv2.VideoCapture(source)
    sampled: list[SampledFrame] = []
    try:
        if not second.isOpened():
            raise VideoFrameSamplingError(
                f"Video could not be reopened for sampling: {video_path}"
            )
        index = 0
        previous_timestamp = -1.0
        while index < actual_count:
            ok, frame = second.read()
            if not ok:
                break
            if index in selected and is_valid_frame(frame):
                timestamp = _frame_timestamp(second, index, fps, previous_timestamp)
                if timestamp is not None:
                    previous_timestamp = timestamp
                sampled.append(
                    SampledFrame(
                        frame_index=index,
                        timestamp_seconds=timestamp,
                        rgb=np.ascontiguousarray(
                            cv2.cvtColor(frame, cv2.COLOR_BGR2RGB),
                            dtype=np.uint8,
                        ),
                    )
                )
            index += 1
    finally:
        second.release()

    if not sampled:
        raise VideoFrameSamplingError(f"Video has no valid sampled frames: {video_path}")

    duration = actual_count / fps if fps is not None else None
    return SampledVideo(
        metadata=VideoMetadata(
            source=source,
            fps=fps,
            width=width,
            height=height,
            frame_count=actual_count,
            duration_seconds=duration,
        ),
        frames=tuple(sampled),
    )


def _valid_reported_frame_count(value: object) -> Optional[int]:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < 0 or not number.is_integer():
        return None
    return int(number)


def _positive_finite_float(value: object) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def _positive_integral_dimension(value: object) -> int:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return 0
    if not math.isfinite(number) or number <= 0 or not number.is_integer():
        return 0
    return int(number)


def _frame_timestamp(
    capture: object,
    index: int,
    fps: Optional[float],
    previous: float,
) -> Optional[float]:
    try:
        value = float(capture.get(cv2.CAP_PROP_POS_MSEC)) / 1000.0
    except (AttributeError, TypeError, ValueError, OverflowError, cv2.error):
        value = float("nan")
    if math.isfinite(value) and value >= 0 and value > previous:
        return value
    return index / fps if fps is not None else None
