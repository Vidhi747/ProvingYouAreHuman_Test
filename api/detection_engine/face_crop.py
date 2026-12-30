"""Landmark-guided aligned face crops using shared MediaPipe results.

This avoids running a second face detector: callers pass the 478 landmarks
already returned by ``MediaPipeFaceLandmarker``. The five-point similarity
alignment and margin follow DeepfakeBench's destination geometry. Coordinates
are derived from MediaPipe's eye corners, nose tip, and mouth corners, so this
is a compatible approximation rather than identical dlib 81-point input.
"""

from __future__ import annotations

import cv2
import numpy as np
from numpy.typing import NDArray
from collections.abc import Iterator

from .frames import SampledVideo
from .landmarks import LandmarkFrame


def align_face_from_landmarks(rgb: NDArray[np.uint8],
                              points_xyz: NDArray[np.float32],
                              output_size: int = 256,
                              margin: float = 1.3) -> NDArray[np.uint8]:
    """Return a square RGB `uint8` aligned face crop from 478 normalized points.

    Raises ``ValueError`` for invalid images/landmarks or a degenerate
    transform. This function does not detect faces; use the exact landmarks
    computed for the same FPI frame so inference shares upstream work.
    """
    if not isinstance(rgb, np.ndarray) or rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3 or not rgb.size:
        raise ValueError("rgb must be a non-empty uint8 HWC image")
    points = np.asarray(points_xyz)
    if points.dtype != np.float32 or points.shape != (478, 3) or not np.isfinite(points).all():
        raise ValueError("points_xyz must be finite float32 coordinates shaped (478, 3)")
    if isinstance(output_size, bool) or not isinstance(output_size, int) or output_size <= 0:
        raise ValueError("output_size must be a positive integer")
    if not isinstance(margin, (int, float)) or isinstance(margin, bool) or not np.isfinite(margin) or margin < 1:
        raise ValueError("margin must be finite and at least 1")

    height, width = rgb.shape[:2]
    # Mean eye corners, nose tip, and outer lip corners. This is the standard
    # five-point alignment pattern and shares the landmark provider's output.
    eye_left = points[[33, 133], :2].mean(axis=0)
    eye_right = points[[362, 263], :2].mean(axis=0)
    source = np.stack((eye_left, eye_right, points[1, :2], points[61, :2], points[291, :2]))
    source *= np.array([width, height], dtype=np.float32)
    if np.linalg.norm(source[1] - source[0]) < 2:
        raise ValueError("eye landmarks are too close for face alignment")

    base = np.array([[30.2946, 51.6963], [65.5318, 51.5014], [48.0252, 71.7366],
                     [33.5493, 92.3655], [62.7299, 92.2041]], dtype=np.float32)
    base[:, 0] += 8.0
    base *= output_size / 112.0
    pad = output_size * (float(margin) - 1.0) / 2.0
    destination = (base + pad) / float(margin)
    # Least-squares similarity transform, matching the operation performed by
    # skimage.transform.SimilarityTransform. Use every point deterministically.
    src_mean = source.mean(axis=0)
    dst_mean = destination.mean(axis=0)
    src_centered = source - src_mean
    dst_centered = destination - dst_mean
    covariance = src_centered.T @ dst_centered
    u, singular, vt = np.linalg.svd(covariance)
    correction = np.eye(2, dtype=np.float32)
    if np.linalg.det(u @ vt) < 0:
        correction[-1, -1] = -1.0
    rotation = u @ correction @ vt
    denominator = float(np.square(src_centered).sum())
    if denominator <= 1e-8:
        raise ValueError("face landmarks do not define a stable alignment transform")
    scale = float(np.trace(np.diag(singular) @ correction) / denominator)
    linear_row = scale * rotation
    translation = dst_mean - src_mean @ linear_row
    transform = np.column_stack((linear_row.T, translation)).astype(np.float32)
    if not np.isfinite(transform).all() or scale <= 0:
        raise ValueError("face landmarks do not define a stable alignment transform")
    aligned = cv2.warpAffine(rgb, transform, (output_size, output_size),
                             flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
    if aligned.shape != (output_size, output_size, 3) or aligned.dtype != np.uint8:
        raise RuntimeError("face alignment returned an invalid crop")
    return np.ascontiguousarray(aligned)


def iter_syncnet_face_crops_from_landmarks(
    video: SampledVideo,
    landmark_frames: tuple[LandmarkFrame, ...],
    crop_scale: float = 0.40,
) -> Iterator[NDArray[np.uint8]]:
    """Create the temporally smoothed padded face crops expected by SyncNet.

    This uses existing MediaPipe face landmarks instead of running another
    detector. It follows ``syncnet_python/run_pipeline.py``: a square crop
    derived from the face box, a 40% crop margin, median-smoothed box center
    and size (13-frame kernel with zero padding), and constant 110 padding.
    Crops are yielded one at a time to let callers avoid retaining full-size
    high-resolution images. They remain RGB; SyncNet converts to BGR and
    resizes them to 224x224 like the reference OpenCV path.

    The MediaPipe landmark envelope is a detector-box approximation, since
    the upstream implementation uses S3FD boxes. Every FPI frame must have
    exactly one matching face result so the crop sequence stays continuous.
    """
    if not isinstance(video, SampledVideo):
        raise ValueError("video must be a SampledVideo FPI result")
    if video.metadata.fps is None or abs(video.metadata.fps - 25.0) > 1e-3:
        raise ValueError("SyncNet face crops require a 25 fps video")
    if not isinstance(crop_scale, (int, float)) or isinstance(crop_scale, bool) or not np.isfinite(crop_scale) or crop_scale < 0:
        raise ValueError("crop_scale must be finite and non-negative")
    if len(video.frames) < 7:
        raise ValueError("SyncNet face crop smoothing requires at least seven consecutive frames")
    if len(landmark_frames) != len(video.frames):
        raise ValueError("one landmark result is required for every consecutive FPI frame")
    if any(b.frame_index != a.frame_index + 1 for a, b in zip(video.frames, video.frames[1:])):
        raise ValueError("SyncNet requires complete consecutive FPI frames")

    centers_x: list[float] = []
    centers_y: list[float] = []
    half_sizes: list[float] = []
    for frame, result in zip(video.frames, landmark_frames):
        if result.frame_index != frame.frame_index or result.timestamp_seconds != frame.timestamp_seconds:
            raise ValueError("landmark frame indices and timestamps must match FPI output")
        if len(result.faces) != 1:
            raise ValueError("SyncNet requires one continuous single-face track")
        if frame.rgb.dtype != np.uint8 or frame.rgb.ndim != 3 or frame.rgb.shape[2] != 3:
            raise ValueError("FPI frames must be RGB uint8 HWC arrays")
        points = result.faces[0].points_xyz
        if points.dtype != np.float32 or points.shape != (478, 3) or not np.isfinite(points).all():
            raise ValueError("landmarks must be finite float32 coordinates shaped (478, 3)")
        height, width = frame.rgb.shape[:2]
        xy = points[:, :2] * np.array([width, height], dtype=np.float32)
        minimum = xy.min(axis=0)
        maximum = xy.max(axis=0)
        half_size = float(max(maximum[0] - minimum[0], maximum[1] - minimum[1]) / 2.0)
        if not np.isfinite(half_size) or half_size < 1.0:
            raise ValueError("face landmarks do not define a usable SyncNet crop")
        centers_x.append(float((minimum[0] + maximum[0]) / 2.0))
        centers_y.append(float((minimum[1] + maximum[1]) / 2.0))
        half_sizes.append(half_size)

    def median_filter_reference(values: list[float]) -> np.ndarray:
        # scipy.signal.medfilt, used upstream, applies zero padding at edges.
        padded = np.pad(np.asarray(values, dtype=np.float64), (6, 6), mode="constant")
        return np.median(np.lib.stride_tricks.sliding_window_view(padded, 13), axis=1)

    smooth_x = median_filter_reference(centers_x)
    smooth_y = median_filter_reference(centers_y)
    smooth_size = median_filter_reference(half_sizes)
    scale = float(crop_scale)
    for frame, cx, cy, half_size in zip(video.frames, smooth_x, smooth_y, smooth_size):
        height, width = frame.rgb.shape[:2]
        pad = max(1, int(half_size * (1.0 + 2.0 * scale)))
        padded = np.pad(frame.rgb, ((pad, pad), (pad, pad), (0, 0)),
                        mode="constant", constant_values=110)
        left = int(cx - half_size * (1.0 + scale)) + pad
        right = int(cx + half_size * (1.0 + scale)) + pad
        top = int(cy - half_size) + pad
        bottom = int(cy + half_size * (1.0 + 2.0 * scale)) + pad
        crop = padded[top:bottom, left:right]
        if crop.size == 0 or crop.shape[0] == 0 or crop.shape[1] == 0:
            raise ValueError("SyncNet face crop is empty after padding")
        yield np.ascontiguousarray(crop)


def syncnet_face_crops_from_landmarks(
    video: SampledVideo,
    landmark_frames: tuple[LandmarkFrame, ...],
    crop_scale: float = 0.40,
) -> tuple[NDArray[np.uint8], ...]:
    """Compatibility wrapper returning all smoothed SyncNet crops as a tuple."""
    return tuple(iter_syncnet_face_crops_from_landmarks(video, landmark_frames, crop_scale))
