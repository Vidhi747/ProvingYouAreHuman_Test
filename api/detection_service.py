"""Integrated Detection Engine service boundary for the existing FastAPI app."""

from functools import lru_cache
import logging
from pathlib import Path
import os
import subprocess
import tempfile
import threading
from typing import Callable

import cv2
import imageio_ffmpeg


MAX_VIDEO_SIZE = 50 * 1024 * 1024
VALID_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".flv", ".webm"}
TEMP_DIR = Path(tempfile.gettempdir()) / "proving_you_are_human_detection"
TEMP_DIR.mkdir(parents=True, exist_ok=True)
ANALYSIS_SLOT = threading.BoundedSemaphore(1)
logger = logging.getLogger(__name__)


class DetectionAnalysisBusyError(RuntimeError):
    """Raised when another live media window is already being analyzed."""


def acquire_analysis_slot() -> None:
    if not ANALYSIS_SLOT.acquire(blocking=False):
        raise DetectionAnalysisBusyError("Another live media window is still being analyzed.")


def release_analysis_slot() -> None:
    ANALYSIS_SLOT.release()


def configured_asset_dir() -> Path:
    configured = os.getenv("DETECTION_ASSET_DIR")
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path(__file__).resolve().parent / "models" / "pretrained").resolve()


@lru_cache(maxsize=1)
def get_detection_engine():
    """Load all available local checkpoints independently and fail closed."""
    from api.detection_engine.pipeline import DetectionEngine

    return DetectionEngine.from_pretrained_assets(
        configured_asset_dir(),
        device="cpu",
        spool_frames_to_disk=True,
        spool_dir=TEMP_DIR,
    )


def video_metadata(video_path: Path) -> dict:
    capture = cv2.VideoCapture(str(video_path))
    try:
        if not capture.isOpened():
            raise ValueError("Video stream is unreadable or unsupported.")
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        return {
            "fps": round(fps, 2) if fps > 0 else 0.0,
            "width": width,
            "height": height,
            "frame_count": frame_count,
        }
    finally:
        capture.release()


def validate_video_filename(filename: str) -> str:
    if not filename:
        raise ValueError("No file provided.")
    suffix = Path(filename).suffix.lower()
    if suffix not in VALID_VIDEO_EXTENSIONS:
        allowed = ", ".join(sorted(VALID_VIDEO_EXTENSIONS))
        raise ValueError(f"Unsupported format: {suffix}. Allowed: {allowed}")
    return suffix


def analyze_mp4(
    video_path: Path,
    progress_callback: Callable[[int, str], None] | None = None,
    *,
    analysis_slot_acquired: bool = False,
):
    acquired_here = False
    if not analysis_slot_acquired:
        acquire_analysis_slot()
        acquired_here = True
    try:
        return get_detection_engine().run(video_path, progress_callback=progress_callback)
    finally:
        if acquired_here:
            release_analysis_slot()


def analyze_voice_wav(audio_path: Path):
    """Decode and analyze a bounded PCM WAV through the configured AASIST asset."""
    from api.detection_engine.audio import (
        AASIST_WINDOW_SAMPLES,
        decode_wav_mono_16k,
    )

    decoded = decode_wav_mono_16k(audio_path)

    asset_dir = configured_asset_dir()
    checkpoint = asset_dir / "AASIST.pth"
    if not checkpoint.is_file():
        raise FileNotFoundError("AASIST checkpoint is unavailable.")

    try:
        from api.detection_engine.aasist import AASISTDetector
    except ModuleNotFoundError as exc:
        raise RuntimeError("PyTorch is unavailable.") from exc

    detector = AASISTDetector.load(checkpoint, "cpu")
    starts = []
    scores = []
    for start in range(0, decoded.waveform_mono.size, AASIST_WINDOW_SAMPLES):
        segment = decoded.waveform_mono[start:start + AASIST_WINDOW_SAMPLES]
        scores.append(detector.predict_spoof_probability(segment, decoded.sample_rate))
        starts.append(start / decoded.sample_rate)
    mean_score = sum(scores) / len(scores) if scores else None
    return decoded, starts, scores, mean_score


def normalize_live_window(source_path: Path, output_path: Path) -> None:
    """Transcode a browser-recorded A/V window to an MP4 with aligned tracks."""
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(source_path),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ar",
        "16000",
        "-ac",
        "1",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    result = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        timeout=90,
    )
    if result.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
        detail = result.stderr.strip()[-500:]
        for path in (source_path, output_path):
            detail = detail.replace(str(path), "<temporary media>")
        logger.warning("Could not normalize live media: %s", detail or "FFmpeg produced no output.")
        raise ValueError(
            "Could not decode this live audio/video window. Check that it contains supported audio and video."
        )
