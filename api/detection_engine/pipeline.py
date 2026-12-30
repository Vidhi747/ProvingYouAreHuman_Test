"""Application-independent orchestration for the Detection Engine.

This module does not change or format the FastAPI response. It composes the
existing FPI and checkpoint adapters and returns typed evidence for a caller.
Unavailable modalities remain explicit and fail closed.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from .aasist import AASISTDetector
from .audio import AASIST_WINDOW_SAMPLES, DecodedWaveform, decode_wav_mono_16k
from .face_crop import (align_face_from_landmarks,
                        iter_syncnet_face_crops_from_landmarks)
from .frames import SampledFrame, SampledVideo, sample_video_frames
from .media_foundation import (
    DEFAULT_MAX_DECODED_AUDIO_BYTES,
    DEFAULT_MAX_DECODED_VIDEO_BYTES,
    DEFAULT_MAX_SPOOLED_VIDEO_BYTES,
    audio_aligned_to_video as rebase_embedded_audio,
    decode_mp4,
    resample_video_25fps,
)
from .landmarks import (
    BlinkEvent, FaceFeatureFrame, FaceFeatureSummary, LandmarkFrame,
    MediaPipeFaceLandmarker, compute_face_feature_sequence,
)
from .syncnet import SyncNetResult, SyncNetV2
from .xception import VideoXceptionResult, XceptionFaceDetector

XCEPTION_FRAME_STRIDE = 10


def _xception_scoring_frame_indices(frames: tuple[SampledFrame, ...]) -> frozenset[int]:
    return frozenset(
        frame.frame_index
        for index, frame in enumerate(frames)
        if index % XCEPTION_FRAME_STRIDE == 0
    )


class ComponentState(str, Enum):
    AVAILABLE = "available"
    SKIPPED = "skipped"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class FaceEvidence:
    state: ComponentState
    processed_frames: int = 0
    detected_faces: int = 0
    aligned_crops: int = 0
    reason: Optional[str] = None
    frame_indices: tuple[int, ...] = ()
    timestamps_seconds: tuple[Optional[float], ...] = ()
    feature_frames: tuple[FaceFeatureFrame, ...] = ()
    feature_summary: Optional[FaceFeatureSummary] = None
    blink_events: tuple[BlinkEvent, ...] = ()


@dataclass(frozen=True, slots=True)
class VideoEvidence:
    state: ComponentState
    result: Optional[VideoXceptionResult] = None
    reason: Optional[str] = None


@dataclass(frozen=True, slots=True)
class AudioEvidence:
    state: ComponentState
    waveform_sample_rate: Optional[int] = None
    source_sample_rate: Optional[int] = None
    source_channels: Optional[int] = None
    duration_seconds: Optional[float] = None
    segment_start_seconds: tuple[float, ...] = ()
    segment_spoof_probabilities: tuple[float, ...] = ()
    mean_spoof_probability: Optional[float] = None
    reason: Optional[str] = None


@dataclass(frozen=True, slots=True)
class SyncEvidence:
    state: ComponentState
    result: Optional[SyncNetResult] = None
    reason: Optional[str] = None
    start_grid_frame_index: Optional[int] = None
    frame_count: int = 0


@dataclass(frozen=True, slots=True)
class DetectionReport:
    video_source: str
    sampled_video: SampledVideo
    faces: FaceEvidence
    video: VideoEvidence
    audio: AudioEvidence
    sync: SyncEvidence
    # (25-fps grid index, original decoded source frame index, source PTS/100 ns)
    source_frame_mapping: tuple[tuple[int, int, int], ...] = ()
    _resource_owner: object = None

    def close(self) -> None:
        """Release temporary media resources owned by this report."""
        close = getattr(self._resource_owner, "close", None)
        if callable(close):
            close()


LandmarkerFactory = Callable[[], MediaPipeFaceLandmarker]


class DetectionEngine:
    """Connect local model adapters while keeping each component optional.

    Without a WAV sidecar, the engine decodes embedded MP4 audio/video with
    Windows Media Foundation and rebases the audio from measured stream PTS.
    A supplied WAV retains the older explicit-alignment contract.
    """

    def __init__(self, *, xception: Optional[XceptionFaceDetector] = None,
                 aasist: Optional[AASISTDetector] = None,
                 syncnet: Optional[SyncNetV2] = None,
                 landmarker_factory: Optional[LandmarkerFactory] = None,
                 sample_count: int = 150,
                 blink_score_threshold: Optional[float] = None,
                 unavailable_reasons: Optional[dict[str, str]] = None,
                 max_decoded_video_bytes: int = DEFAULT_MAX_DECODED_VIDEO_BYTES,
                 max_decoded_audio_bytes: int = DEFAULT_MAX_DECODED_AUDIO_BYTES,
                 spool_frames_to_disk: bool = False,
                 spool_dir: str | Path | None = None,
                 max_spooled_video_bytes: int = DEFAULT_MAX_SPOOLED_VIDEO_BYTES) -> None:
        if isinstance(sample_count, bool) or not isinstance(sample_count, int) or sample_count <= 0:
            raise ValueError("sample_count must be a positive integer")
        if blink_score_threshold is not None and (
            not isinstance(blink_score_threshold, (int, float)) or
            isinstance(blink_score_threshold, bool) or not math.isfinite(blink_score_threshold) or
            not 0.0 <= blink_score_threshold <= 1.0
        ):
            raise ValueError("blink_score_threshold must be None or a finite number in [0, 1]")
        self.xception = xception
        self.aasist = aasist
        self.syncnet = syncnet
        self.landmarker_factory = landmarker_factory
        self.sample_count = sample_count
        self.blink_score_threshold = blink_score_threshold
        self.unavailable_reasons = dict(unavailable_reasons or {})
        for name, value in (("max_decoded_video_bytes", max_decoded_video_bytes),
                            ("max_decoded_audio_bytes", max_decoded_audio_bytes)):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        self.max_decoded_video_bytes = max_decoded_video_bytes
        self.max_decoded_audio_bytes = max_decoded_audio_bytes
        self.spool_frames_to_disk = spool_frames_to_disk
        self.spool_dir = spool_dir
        self.max_spooled_video_bytes = max_spooled_video_bytes

    @classmethod
    def from_pretrained_assets(cls, asset_dir: str | Path, device: str = "cpu",
                               sample_count: int = 150,
                               max_decoded_video_bytes: int = DEFAULT_MAX_DECODED_VIDEO_BYTES,
                               max_decoded_audio_bytes: int = DEFAULT_MAX_DECODED_AUDIO_BYTES,
                               spool_frames_to_disk: bool = False,
                               spool_dir: str | Path | None = None,
                               max_spooled_video_bytes: int = DEFAULT_MAX_SPOOLED_VIDEO_BYTES) -> "DetectionEngine":
        """Load each available exact local asset independently and safely."""
        root = Path(asset_dir)
        reasons: dict[str, str] = {}

        def load_component(name: str, loader, filename: str):
            try:
                return loader(root / filename, device)
            except Exception as exc:
                reasons[name] = str(exc)
                return None

        xception = load_component("xception", XceptionFaceDetector.load, "xception_best.pth")
        aasist = load_component("aasist", AASISTDetector.load, "AASIST.pth")
        syncnet = load_component("syncnet", SyncNetV2.load, "syncnet_v2.model")
        face_path = root / "face_landmarker.task"
        if not face_path.is_file():
            existing_liveness_asset = (
                Path(__file__).resolve().parents[1] / "liveness" / "face_landmarker.task"
            )
            if existing_liveness_asset.is_file():
                face_path = existing_liveness_asset

        def make_landmarker():
            return MediaPipeFaceLandmarker(face_path)

        if not face_path.is_file():
            reasons["landmarks"] = f"Face Landmarker asset not found: {face_path}"
            factory = None
        else:
            factory = make_landmarker
        return cls(xception=xception, aasist=aasist, syncnet=syncnet,
                   landmarker_factory=factory, sample_count=sample_count,
                   unavailable_reasons=reasons,
                   max_decoded_video_bytes=max_decoded_video_bytes,
                   max_decoded_audio_bytes=max_decoded_audio_bytes,
                   spool_frames_to_disk=spool_frames_to_disk, spool_dir=spool_dir,
                   max_spooled_video_bytes=max_spooled_video_bytes)

    def run(self, video_path: str | Path, audio_wav_path: Optional[str | Path] = None,
            *, audio_aligned_to_video: bool = False,
            progress_callback: Optional[Callable[[int, str], None]] = None) -> DetectionReport:
        """Run all feasible components once over a single FPI video sample.

        The FPI is invoked once. A complete 25 fps video within `sample_count`
        can feed SyncNet; a sparse or non-25-fps sample is explicitly skipped.
        Audio decoding/model errors are isolated from video component results.
        """
        if not isinstance(audio_aligned_to_video, bool):
            raise ValueError("audio_aligned_to_video must be a bool")

        def report_progress(progress: int, message: str) -> None:
            if progress_callback is not None:
                progress_callback(progress, message)

        source_frame_mapping: tuple[tuple[int, int, int], ...] = ()
        embedded_audio = audio_wav_path is None
        report_progress(25, "Decoding and synchronizing audio/video")
        if embedded_audio:
            container = decode_mp4(
                video_path,
                max_decoded_video_bytes=self.max_decoded_video_bytes,
                max_decoded_audio_bytes=self.max_decoded_audio_bytes,
                spool_frames_to_disk=self.spool_frames_to_disk,
                spool_dir=self.spool_dir,
                max_spooled_video_bytes=self.max_spooled_video_bytes,
            )
            try:
                sampled, source_indices, source_pts = resample_video_25fps(container)
                source_frame_mapping = tuple(
                    (grid_index, int(source_index), int(source_pts_100ns))
                    for grid_index, (source_index, source_pts_100ns)
                    in enumerate(zip(source_indices, source_pts))
                )
                waveform = rebase_embedded_audio(container)
                decoded: Optional[DecodedWaveform] = DecodedWaveform(
                    waveform, 16_000, container.audio_source_sample_rate,
                    container.audio_source_channels, waveform.size / 16_000)
                audio_error = None
            except BaseException:
                container.close()
                raise
        else:
            sampled = sample_video_frames(video_path, sample_count=self.sample_count)
            try:
                decoded = decode_wav_mono_16k(audio_wav_path)
                audio_error = None
            except Exception as exc:
                decoded = None
                audio_error = str(exc)
        report_progress(38, "Media decoded and synchronized")

        landmark_results: Optional[tuple[LandmarkFrame, ...]] = None
        report_progress(38, "Detecting facial landmarks")
        if self.landmarker_factory is None:
            faces = FaceEvidence(ComponentState.UNAVAILABLE,
                                 reason=self.unavailable_reasons.get(
                                     "landmarks", "No face landmark provider is configured."))
        else:
            try:
                provider = self.landmarker_factory()
                try:
                    landmark_results = provider.extract(sampled)
                finally:
                    close = getattr(provider, "close", None)
                    if callable(close):
                        close()
                if len(landmark_results) != len(sampled.frames) or any(
                    item.frame_index != frame.frame_index or
                    not _timestamps_match(item.timestamp_seconds, frame.timestamp_seconds)
                    for frame, item in zip(sampled.frames, landmark_results)
                ):
                    raise ValueError("landmarker frame indices/timestamps do not match FPI output")
                face_count = sum(len(item.faces) for item in landmark_results)
                first_rgb = sampled.frames[0].rgb
                features = compute_face_feature_sequence(
                    landmark_results,
                    (int(first_rgb.shape[1]), int(first_rgb.shape[0])),
                    self.blink_score_threshold,
                    expected_fps=sampled.metadata.fps,
                )
                faces = FaceEvidence(
                    ComponentState.AVAILABLE, len(landmark_results), face_count,
                    frame_indices=tuple(item.frame_index for item in landmark_results),
                    timestamps_seconds=tuple(item.timestamp_seconds for item in landmark_results),
                    feature_frames=features.frames,
                    feature_summary=features.summary,
                    blink_events=features.blink_events,
                )
            except Exception as exc:
                landmark_results = None
                faces = FaceEvidence(ComponentState.UNAVAILABLE,
                                     reason=f"Landmark inference unavailable: {exc}")
        report_progress(52, "Facial landmark analysis complete")

        crop_cache: dict[int, np.ndarray] = {}
        crop_errors: list[str] = []
        report_progress(52, "Preparing shared face crops")
        if landmark_results is not None:
            for frame, item in zip(sampled.frames, landmark_results):
                if not item.faces:
                    continue
                try:
                    crop_cache[frame.frame_index] = align_face_from_landmarks(
                        frame.rgb, item.faces[0].points_xyz)
                except Exception as exc:
                    crop_errors.append(f"frame {frame.frame_index}: {exc}")
            faces = FaceEvidence(faces.state, faces.processed_frames,
                                 faces.detected_faces, len(crop_cache),
                                 "; ".join(crop_errors) if crop_errors else None,
                                 faces.frame_indices, faces.timestamps_seconds,
                                 faces.feature_frames, faces.feature_summary,
                                 faces.blink_events)
        report_progress(60, "Shared face crops prepared")

        report_progress(60, "Analyzing video frames")
        if self.xception is None:
            video = VideoEvidence(ComponentState.UNAVAILABLE,
                                  reason=self.unavailable_reasons.get(
                                      "xception", "Xception backend is not configured."))
        elif landmark_results is None:
            video = VideoEvidence(ComponentState.SKIPPED,
                                  reason="Xception needs landmarks for aligned face crops.")
        elif not crop_cache:
            video = VideoEvidence(ComponentState.SKIPPED,
                                  reason="No aligned face crops were available.")
        else:
            try:
                xception_frames = _xception_scoring_frame_indices(sampled.frames)
                result = self.xception.predict_sampled_video(
                    sampled,
                    lambda frame: crop_cache.get(frame.frame_index)
                    if frame.frame_index in xception_frames else None,
                )
                video = VideoEvidence(ComponentState.AVAILABLE, result)
            except Exception as exc:
                video = VideoEvidence(ComponentState.FAILED, reason=str(exc))
        report_progress(73, f"Video assessment {video.state.value}")

        report_progress(73, "Analyzing audio segments")
        if decoded is None:
            audio_state = ComponentState.SKIPPED if audio_wav_path is None else ComponentState.FAILED
            audio = AudioEvidence(audio_state, reason=audio_error)
        elif self.aasist is None:
            audio = AudioEvidence(ComponentState.UNAVAILABLE,
                                  decoded.sample_rate, decoded.source_sample_rate,
                                  decoded.source_channels, decoded.duration_seconds,
                                  reason=self.unavailable_reasons.get(
                                      "aasist", "AASIST backend is not configured."))
        else:
            starts: list[float] = []
            scores: list[float] = []
            try:
                for start in range(0, decoded.waveform_mono.size, AASIST_WINDOW_SAMPLES):
                    segment = decoded.waveform_mono[start:start + AASIST_WINDOW_SAMPLES]
                    scores.append(self.aasist.predict_spoof_probability(segment, 16_000))
                    starts.append(start / 16_000)
                audio = AudioEvidence(
                    ComponentState.AVAILABLE, decoded.sample_rate,
                    decoded.source_sample_rate, decoded.source_channels,
                    decoded.duration_seconds, tuple(starts), tuple(scores),
                    float(math.fsum(scores) / len(scores)),
                )
            except Exception as exc:
                audio = AudioEvidence(
                    ComponentState.FAILED, decoded.sample_rate,
                    decoded.source_sample_rate, decoded.source_channels,
                    decoded.duration_seconds, tuple(starts), tuple(scores),
                    reason=str(exc),
                )
        report_progress(85, f"Sound assessment {audio.state.value}")

        report_progress(85, "Assessing lip synchronization")
        if self.syncnet is None:
            sync = SyncEvidence(
                ComponentState.UNAVAILABLE,
                reason=self.unavailable_reasons.get(
                    "syncnet", "SyncNet backend is not configured."))
        elif decoded is None:
            sync = SyncEvidence(
                ComponentState.SKIPPED,
                reason="SyncNet requires a decoded, aligned mono 16 kHz WAV.")
        elif not (embedded_audio or audio_aligned_to_video):
            sync = SyncEvidence(
                ComponentState.SKIPPED,
                reason="Audio/video start alignment was not explicitly confirmed.")
        elif landmark_results is None:
            sync = SyncEvidence(
                ComponentState.SKIPPED,
                reason="SyncNet requires shared face landmarks for a continuous face track.")
        else:
            try:
                run = _longest_continuous_single_face_run(sampled, landmark_results)
                if run is None:
                    raise ValueError(
                        "SyncNet requires at least seven consecutive 25 fps frames with one valid face.")
                start, stop = run
                run_video = SampledVideo(sampled.metadata, sampled.frames[start:stop])
                run_landmarks = landmark_results[start:stop]
                run_start_seconds = _seconds_from_video_start(sampled, start)
                audio_start = int(round(run_start_seconds * 16_000))
                audio_stop = audio_start + (stop - start) * 640
                if audio_start < 0 or audio_stop > decoded.waveform_mono.size:
                    raise ValueError("aligned audio does not cover the continuous face track")
                run_audio = np.ascontiguousarray(decoded.waveform_mono[audio_start:audio_stop],
                                                 dtype=np.float32)
                syncnet_crops = iter_syncnet_face_crops_from_landmarks(run_video, run_landmarks)
                result = self.syncnet.compare_crops(
                    syncnet_crops, run_audio,
                    expected_frame_count=len(run_video.frames), batch_size=8)
                sync = SyncEvidence(ComponentState.AVAILABLE,
                                    result,
                                    start_grid_frame_index=start,
                                    frame_count=stop - start)
            except ValueError as exc:
                sync = SyncEvidence(ComponentState.SKIPPED, reason=str(exc))
            except Exception as exc:
                sync = SyncEvidence(ComponentState.FAILED, reason=str(exc))
        report_progress(95, f"Lip synchronization assessment {sync.state.value}")

        return DetectionReport(str(video_path), sampled, faces, video, audio, sync,
                               source_frame_mapping, container if embedded_audio else None)


def _timestamps_match(left: Optional[float], right: Optional[float]) -> bool:
    if left is None or right is None:
        return left is None and right is None
    return math.isfinite(left) and math.isfinite(right) and abs(left - right) <= 1e-6


def _longest_continuous_single_face_run(
    sampled: SampledVideo,
    landmarks: tuple[LandmarkFrame, ...],
) -> Optional[tuple[int, int]]:
    """Return the longest contiguous 25 fps run containing exactly one face.

    Frame adjacency and timestamp spacing are both checked so missing or
    malformed results cannot be silently bridged into a SyncNet sequence.
    The returned range is half-open and indexes the shared FPI/landmark tuples.
    """
    if len(sampled.frames) != len(landmarks):
        return None
    best: Optional[tuple[int, int]] = None
    start: Optional[int] = None
    previous = None
    for index, (frame, result) in enumerate(zip(sampled.frames, landmarks)):
        valid = (
            result.frame_index == frame.frame_index
            and _timestamps_match(result.timestamp_seconds, frame.timestamp_seconds)
            and len(result.faces) == 1
            and frame.timestamp_seconds is not None
            and math.isfinite(frame.timestamp_seconds)
        )
        contiguous = (valid and previous is not None
                      and frame.frame_index == previous.frame_index + 1
                      and abs((frame.timestamp_seconds - previous.timestamp_seconds) - 0.04) <= 1e-3)
        if not valid or (previous is not None and not contiguous):
            if start is not None and (best is None or index - start > best[1] - best[0]):
                best = (start, index)
            start = index if valid else None
        elif start is None:
            start = index
        previous = frame if valid else None
    if start is not None and (best is None or len(sampled.frames) - start > best[1] - best[0]):
        best = (start, len(sampled.frames))
    return best if best is not None and best[1] - best[0] >= 7 else None


def _seconds_from_video_start(sampled: SampledVideo, frame_index: int) -> float:
    """Return a frame timestamp relative to the first sampled frame."""
    first = sampled.frames[0].timestamp_seconds
    current = sampled.frames[frame_index].timestamp_seconds
    if first is None or current is None or not math.isfinite(first) or not math.isfinite(current):
        raise ValueError("SyncNet requires finite frame timestamps")
    delta = current - first
    if delta < -1e-6:
        raise ValueError("SyncNet frame timestamps are not ordered")
    return max(0.0, delta)
