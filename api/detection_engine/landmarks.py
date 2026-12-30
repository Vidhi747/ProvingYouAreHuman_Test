"""MediaPipe Face Landmarker adapter with model-independent output types."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np
from numpy.typing import NDArray
import cv2

from .frames import SampledVideo
from .inference import ModelUnavailableError


@dataclass(frozen=True, slots=True)
class FaceLandmark:
    """Normalized Face Landmarker coordinates, independent of MediaPipe types."""

    points_xyz: NDArray[np.float32]  # (478, 3), normalized x/y and model z
    blendshapes: tuple[tuple[str, float], ...]


@dataclass(frozen=True, slots=True)
class LandmarkFrame:
    frame_index: int
    timestamp_seconds: Optional[float]
    faces: tuple[FaceLandmark, ...]


@dataclass(frozen=True, slots=True)
class HeadPose:
    """Approximate Euler head pose in degrees from a generic face template."""

    yaw_degrees: float
    pitch_degrees: float
    roll_degrees: float


@dataclass(frozen=True, slots=True)
class FaceSignals:
    """Per-frame geometric signals; none is a deepfake probability."""

    eye_aspect_ratio: float
    mouth_open_ratio: float
    left_iris_offset_xy: tuple[float, float]
    right_iris_offset_xy: tuple[float, float]
    normalized_landmark_motion: Optional[float]
    left_eye_aspect_ratio: Optional[float] = None
    right_eye_aspect_ratio: Optional[float] = None
    head_pose: Optional[HeadPose] = None
    mouth_open_velocity_per_second: Optional[float] = None
    normalized_landmark_speed_per_second: Optional[float] = None
    left_blink_score: Optional[float] = None
    right_blink_score: Optional[float] = None


@dataclass(frozen=True, slots=True)
class FaceFeatureFrame:
    frame_index: int
    timestamp_seconds: Optional[float]
    signals: Optional[FaceSignals]
    reason: Optional[str] = None


@dataclass(frozen=True, slots=True)
class BlinkEvent:
    eye: str
    start_frame_index: int
    end_frame_index: int
    start_seconds: Optional[float]
    end_seconds: Optional[float]
    peak_score: float


@dataclass(frozen=True, slots=True)
class FaceFeatureSummary:
    frames_with_face: int
    frames_without_valid_face: int
    mean_eye_aspect_ratio: Optional[float]
    mean_mouth_open_ratio: Optional[float]
    mouth_open_range: Optional[float]
    max_abs_mouth_velocity_per_second: Optional[float]
    mean_normalized_landmark_motion: Optional[float]
    max_normalized_landmark_motion: Optional[float]
    head_pose_range_degrees: Optional[tuple[float, float, float]]


@dataclass(frozen=True, slots=True)
class FaceFeatureSequence:
    frames: tuple[FaceFeatureFrame, ...]
    blink_events: tuple[BlinkEvent, ...]
    summary: FaceFeatureSummary


class MediaPipeFaceLandmarker:
    """One runner that consumes existing FPI frames without decoding again."""

    def __init__(self, model_path: str | Path, num_faces: int = 1) -> None:
        path = Path(model_path)
        if not path.is_file():
            raise FileNotFoundError(f"Face Landmarker asset not found: {path}")
        if isinstance(num_faces, bool) or not isinstance(num_faces, int) or num_faces <= 0:
            raise ValueError("num_faces must be a positive integer")
        try:
            import mediapipe as mp
            options = mp.tasks.vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),
                running_mode=mp.tasks.vision.RunningMode.VIDEO,
                num_faces=num_faces,
                output_face_blendshapes=True,
                output_facial_transformation_matrixes=True,
            )
            self._mp = mp
            self._task = mp.tasks.vision.FaceLandmarker.create_from_options(options)
        except Exception as exc:
            raise ModelUnavailableError(
                f"MediaPipe Face Landmarker could not load its runtime/model: {exc}"
            ) from exc

    def close(self) -> None:
        self._task.close()

    def __enter__(self) -> "MediaPipeFaceLandmarker":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def extract(self, video: SampledVideo) -> tuple[LandmarkFrame, ...]:
        if not isinstance(video, SampledVideo):
            raise ValueError("video must be a SampledVideo FPI result")
        if not video.frames:
            raise ValueError("video must contain at least one sampled frame")
        outputs: list[LandmarkFrame] = []
        last_ms = -1
        for ordinal, frame in enumerate(video.frames):
            if (frame.rgb.dtype != np.uint8 or frame.rgb.ndim != 3 or
                    frame.rgb.shape[2] != 3 or not frame.rgb.flags.c_contiguous):
                raise ValueError("FPI frames must be contiguous RGB uint8 HWC arrays")
            if frame.timestamp_seconds is not None:
                proposed = round(frame.timestamp_seconds * 1000)
            elif video.metadata.fps:
                proposed = round(frame.frame_index * 1000 / video.metadata.fps)
            else:
                proposed = ordinal * 40
            timestamp_ms = max(last_ms + 1, proposed)
            last_ms = timestamp_ms
            image = self._mp.Image(
                image_format=self._mp.ImageFormat.SRGB,
                data=frame.rgb,
            )
            result = self._task.detect_for_video(image, timestamp_ms)
            faces: list[FaceLandmark] = []
            for face_i, points in enumerate(result.face_landmarks):
                coords = np.asarray([[p.x, p.y, p.z] for p in points], dtype=np.float32)
                if coords.shape != (478, 3) or not np.isfinite(coords).all():
                    raise RuntimeError("Face Landmarker returned invalid landmark coordinates")
                categories = ()
                if face_i < len(result.face_blendshapes):
                    categories = tuple((c.category_name, float(c.score))
                                       for c in result.face_blendshapes[face_i])
                faces.append(FaceLandmark(coords, categories))
            outputs.append(LandmarkFrame(frame.frame_index, frame.timestamp_seconds, tuple(faces)))
        return tuple(outputs)


def estimate_head_pose(points_xyz: NDArray[np.float32],
                       frame_size: tuple[int, int]) -> Optional[HeadPose]:
    """Estimate approximate yaw/pitch/roll with a generic six-point 3D face.

    `frame_size` is `(width, height)`. The generic template and PnP estimate
    are suitable for relative support signals, not calibrated pose tracking.
    A degenerate or unsolved pose returns `None`.
    """
    points = np.asarray(points_xyz)
    if points.dtype != np.float32 or points.shape != (478, 3) or not np.isfinite(points).all():
        raise ValueError("points_xyz must be finite float32 coordinates shaped (478, 3)")
    if (not isinstance(frame_size, tuple) or len(frame_size) != 2 or
            any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in frame_size)):
        raise ValueError("frame_size must be a positive integer (width, height) tuple")
    width, height = frame_size

    # This template uses camera image axes (x right, y down, z forward), so
    # chin/mouth have positive y and the facial depth values use positive z.
    model_points = np.array([
        (0.0, 0.0, 0.0),       # nose tip: landmark 1
        (0.0, 330.0, 65.0),  # chin: landmark 152
        (-225.0, -170.0, 135.0),  # image-left outer eye corner: 33
        (225.0, -170.0, 135.0),   # image-right outer eye corner: 263
        (-150.0, 150.0, 125.0), # image-left mouth corner: 61
        (150.0, 150.0, 125.0),  # image-right mouth corner: 291
    ], dtype=np.float64)
    indices = (1, 152, 33, 263, 61, 291)
    image_points = points[list(indices), :2].astype(np.float64)
    image_points *= np.array([width, height], dtype=np.float64)
    focal = float(max(width, height))
    camera = np.array([[focal, 0.0, width / 2.0],
                       [0.0, focal, height / 2.0],
                       [0.0, 0.0, 1.0]], dtype=np.float64)
    try:
        solved, rotation_vector, _ = cv2.solvePnP(
            model_points, image_points, camera, np.zeros((4, 1), dtype=np.float64),
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
        if not solved:
            return None
        rotation, _ = cv2.Rodrigues(rotation_vector)
    except cv2.error:
        return None
    yaw = np.arctan2(-rotation[2, 0], np.hypot(rotation[2, 1], rotation[2, 2]))
    pitch = np.arctan2(rotation[2, 1], rotation[2, 2])
    roll = np.arctan2(rotation[1, 0], rotation[0, 0])
    values = np.degrees((yaw, pitch, roll))
    if not np.isfinite(values).all():
        return None
    return HeadPose(float(values[0]), float(values[1]), float(values[2]))


def compute_face_signals(
    points_xyz: NDArray[np.float32],
    previous_points_xyz: Optional[NDArray[np.float32]] = None,
    *,
    frame_size: Optional[tuple[int, int]] = None,
    previous_mouth_open_ratio: Optional[float] = None,
    delta_seconds: Optional[float] = None,
    blendshapes: tuple[tuple[str, float], ...] = (),
) -> FaceSignals:
    """Compute per-frame eye, mouth, iris, pose and landmark signals.

    If dimensions are provided, normalized landmark coordinates are converted
    to pixels before ratios and PnP; this avoids aspect-ratio distortion. The
    optional previous frame adds displacement and per-second movement. Blink
    blendshape values remain raw model scores; callers choose any event cutoff.
    """
    points = np.asarray(points_xyz)
    if points.dtype != np.float32 or points.shape != (478, 3) or not np.isfinite(points).all():
        raise ValueError("points_xyz must be finite float32 coordinates shaped (478, 3)")
    if frame_size is None:
        xy = points[:, :2].astype(np.float64)
    else:
        if (not isinstance(frame_size, tuple) or len(frame_size) != 2 or
                any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in frame_size)):
            raise ValueError("frame_size must be a positive integer (width, height) tuple")
        xy = points[:, :2].astype(np.float64) * np.array(frame_size, dtype=np.float64)

    if delta_seconds is not None and (not np.isfinite(delta_seconds) or delta_seconds <= 0):
        raise ValueError("delta_seconds must be finite and positive when supplied")
    if previous_mouth_open_ratio is not None and (
        not np.isfinite(previous_mouth_open_ratio) or previous_mouth_open_ratio < 0
    ):
        raise ValueError("previous_mouth_open_ratio must be finite and non-negative")

    def dist(a: int, b: int) -> float:
        return float(np.linalg.norm(xy[a] - xy[b]))

    def ear(indices: tuple[int, int, int, int, int, int]) -> float:
        a, b, c, d, e, f = indices
        width = dist(a, d)
        if width <= 1e-8:
            raise ValueError("eye landmarks have zero width")
        return (dist(b, f) + dist(c, e)) / (2.0 * width)

    # MediaPipe labels facial sides from the subject's perspective. IDs 33/133
    # are the subject's right eye; 362/263 are the subject's left eye.
    left_ear = ear((362, 385, 387, 263, 373, 380))
    right_ear = ear((33, 160, 158, 133, 153, 144))
    eye_ratio = (left_ear + right_ear) / 2.0
    mouth_width = dist(61, 291)
    if mouth_width <= 1e-8:
        raise ValueError("lip landmarks have zero width")
    mouth_ratio = dist(13, 14) / mouth_width

    def iris_offset(iris_ids: tuple[int, ...], corner_a: int, corner_b: int,
                    upper: int, lower: int) -> tuple[float, float]:
        center = xy[list(iris_ids)].mean(axis=0)
        eye_center = (xy[corner_a] + xy[corner_b]) / 2.0
        eye_width = float(np.linalg.norm(xy[corner_a] - xy[corner_b]))
        eye_height = float(np.linalg.norm(xy[upper] - xy[lower]))
        if eye_width <= 1e-8 or eye_height <= 1e-8:
            raise ValueError("iris eye geometry is degenerate")
        delta = center - eye_center
        return float(delta[0] / eye_width), float(delta[1] / eye_height)

    left = iris_offset((473, 474, 475, 476, 477), 362, 263, 386, 374)
    right = iris_offset((468, 469, 470, 471, 472), 33, 133, 159, 145)
    motion: Optional[float] = None
    motion_speed: Optional[float] = None
    if previous_points_xyz is not None:
        prev = np.asarray(previous_points_xyz)
        if prev.dtype != np.float32 or prev.shape != (478, 3) or not np.isfinite(prev).all():
            raise ValueError("previous_points_xyz must be finite float32 shape (478, 3)")
        prev_xy = prev[:, :2].astype(np.float64)
        if frame_size is not None:
            prev_xy *= np.array(frame_size, dtype=np.float64)
        # Mean 2D displacement normalized by current face width.
        face_width = float(np.linalg.norm(xy[234] - xy[454]))
        if face_width <= 1e-8:
            raise ValueError("face landmarks have zero width")
        motion = float(np.linalg.norm(xy - prev_xy, axis=1).mean() / face_width)
        if delta_seconds is not None:
            motion_speed = motion / delta_seconds
    mouth_velocity = None
    if previous_mouth_open_ratio is not None and delta_seconds is not None:
        mouth_velocity = (float(mouth_ratio) - previous_mouth_open_ratio) / delta_seconds

    blendshape_map: dict[str, float] = {}
    for name, score in blendshapes:
        if (not isinstance(name, str) or isinstance(score, (bool, np.bool_)) or
                not isinstance(score, (int, float, np.integer, np.floating)) or
                not np.isfinite(score) or not 0.0 <= score <= 1.0):
            raise ValueError("blendshape names and scores must be valid finite values in [0, 1]")
        blendshape_map[name] = float(score)
    pose = estimate_head_pose(points, frame_size) if frame_size is not None else None
    return FaceSignals(
        float(eye_ratio), float(mouth_ratio), left, right, motion,
        float(left_ear), float(right_ear), pose, mouth_velocity, motion_speed,
        blendshape_map.get("eyeBlinkLeft"), blendshape_map.get("eyeBlinkRight"),
    )


def detect_blink_events(
    frames: tuple[FaceFeatureFrame, ...],
    score_threshold: float,
    max_gap_seconds: Optional[float] = None,
) -> tuple[BlinkEvent, ...]:
    """Group MediaPipe eye-blink blendshape scores above a caller threshold.

    No default threshold is supplied because the score is not calibrated as a
    probability and a binary blink policy requires application-specific
    validation. Missing faces/scores and temporal discontinuities close active
    events safely. If a maximum timestamp gap is supplied, absent or invalid
    timestamps also break continuity.
    """
    if not isinstance(score_threshold, (int, float)) or isinstance(score_threshold, bool) or not np.isfinite(score_threshold) or not 0.0 <= score_threshold <= 1.0:
        raise ValueError("score_threshold must be a finite number in [0, 1]")
    if max_gap_seconds is not None and (
        isinstance(max_gap_seconds, bool) or
        not isinstance(max_gap_seconds, (int, float)) or
        not np.isfinite(max_gap_seconds) or max_gap_seconds <= 0
    ):
        raise ValueError("max_gap_seconds must be None or a finite positive number")
    events: list[BlinkEvent] = []
    for eye, field in (("left", "left_blink_score"), ("right", "right_blink_score")):
        start: Optional[FaceFeatureFrame] = None
        last: Optional[FaceFeatureFrame] = None
        previous: Optional[FaceFeatureFrame] = None
        peak = 0.0

        def close_event() -> None:
            nonlocal start, last, peak
            if start is not None and last is not None:
                events.append(BlinkEvent(eye, start.frame_index, last.frame_index,
                                         start.timestamp_seconds, last.timestamp_seconds,
                                         peak))
            start = last = None
            peak = 0.0

        for frame in frames + (FaceFeatureFrame(-1, None, None, "sequence end"),):
            discontinuity = previous is not None and frame.frame_index != previous.frame_index + 1
            if not discontinuity and previous is not None and max_gap_seconds is not None:
                before, now = previous.timestamp_seconds, frame.timestamp_seconds
                if before is None or now is None:
                    discontinuity = True
                else:
                    delta = now - before
                    discontinuity = not np.isfinite(delta) or delta <= 0 or delta > max_gap_seconds
            if discontinuity:
                close_event()
            signals = frame.signals
            score = getattr(signals, field) if signals is not None else None
            active = score is not None and score >= score_threshold
            if active:
                if start is None:
                    start = frame
                    peak = float(score)
                last = frame
                peak = max(peak, float(score))
            elif start is not None and last is not None:
                close_event()
            previous = frame
    return tuple(events)


def compute_face_feature_sequence(
    landmark_frames: tuple[LandmarkFrame, ...],
    frame_size: tuple[int, int],
    blink_score_threshold: Optional[float] = None,
    expected_fps: Optional[float] = None,
) -> FaceFeatureSequence:
    """Compute safe per-frame and aggregate face features from one track.

    Missing/invalid faces produce a frame record with a reason and break the
    temporal comparison to prevent motion being measured across a gap.
    Threshold-based blink events are only produced when the caller explicitly
    supplies `blink_score_threshold`.
    """
    if not isinstance(landmark_frames, tuple):
        raise ValueError("landmark_frames must be a tuple")
    if (not isinstance(frame_size, tuple) or len(frame_size) != 2 or
            any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in frame_size)):
        raise ValueError("frame_size must be a positive integer (width, height) tuple")
    if blink_score_threshold is not None and (
        not isinstance(blink_score_threshold, (int, float)) or
        isinstance(blink_score_threshold, bool) or not np.isfinite(blink_score_threshold) or
        not 0.0 <= blink_score_threshold <= 1.0
    ):
        raise ValueError("blink_score_threshold must be None or a finite number in [0, 1]")
    if expected_fps is not None and (
        isinstance(expected_fps, bool) or
        not isinstance(expected_fps, (int, float)) or
        not np.isfinite(expected_fps) or expected_fps <= 0
    ):
        raise ValueError("expected_fps must be None or a finite positive number")
    output: list[FaceFeatureFrame] = []
    previous_points: Optional[NDArray[np.float32]] = None
    previous_mouth: Optional[float] = None
    previous_time: Optional[float] = None
    for frame in landmark_frames:
        if len(frame.faces) != 1:
            reason = "no face detected" if not frame.faces else "multiple faces are ambiguous for temporal features"
            output.append(FaceFeatureFrame(frame.frame_index, frame.timestamp_seconds, None, reason))
            previous_points = previous_mouth = previous_time = None
            continue
        points = frame.faces[0].points_xyz
        delta = None
        if (frame.timestamp_seconds is not None and previous_time is not None and
                np.isfinite(frame.timestamp_seconds) and frame.timestamp_seconds > previous_time):
            delta = frame.timestamp_seconds - previous_time
        try:
            signals = compute_face_signals(
                points, previous_points, frame_size=frame_size,
                previous_mouth_open_ratio=previous_mouth, delta_seconds=delta,
                blendshapes=frame.faces[0].blendshapes,
            )
            output.append(FaceFeatureFrame(frame.frame_index, frame.timestamp_seconds, signals))
            previous_points = points
            previous_mouth = signals.mouth_open_ratio
            previous_time = frame.timestamp_seconds if frame.timestamp_seconds is not None else None
        except (TypeError, ValueError, cv2.error) as exc:
            output.append(FaceFeatureFrame(frame.frame_index, frame.timestamp_seconds, None,
                                           f"invalid face features: {exc}"))
            previous_points = previous_mouth = previous_time = None

    valid = [item.signals for item in output if item.signals is not None]
    ears = [item.eye_aspect_ratio for item in valid]
    mouths = [item.mouth_open_ratio for item in valid]
    motions = [item.normalized_landmark_motion for item in valid
               if item.normalized_landmark_motion is not None]
    mouth_velocities = [abs(item.mouth_open_velocity_per_second) for item in valid
                        if item.mouth_open_velocity_per_second is not None]
    poses = [item.head_pose for item in valid if item.head_pose is not None]
    pose_range = None
    if poses:
        pose_range = tuple(float(max(getattr(pose, axis) for pose in poses) -
                                 min(getattr(pose, axis) for pose in poses))
                           for axis in ("yaw_degrees", "pitch_degrees", "roll_degrees"))
    summary = FaceFeatureSummary(
        len(valid), len(output) - len(valid),
        float(np.mean(ears)) if ears else None,
        float(np.mean(mouths)) if mouths else None,
        float(max(mouths) - min(mouths)) if mouths else None,
        float(max(mouth_velocities)) if mouth_velocities else None,
        float(np.mean(motions)) if motions else None,
        float(max(motions)) if motions else None,
        pose_range,
    )
    # Permit timestamp jitter up to half a nominal period; beyond 1.5 periods
    # there is insufficient temporal evidence to join one blink event.
    blink_gap = 1.5 / float(expected_fps) if expected_fps is not None else None
    blink_events = (detect_blink_events(tuple(output), float(blink_score_threshold), blink_gap)
                    if blink_score_threshold is not None else ())
    return FaceFeatureSequence(tuple(output), blink_events, summary)
