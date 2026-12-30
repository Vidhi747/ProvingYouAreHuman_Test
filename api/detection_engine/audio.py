"""Voice input validation and fail-closed anti-spoof inference boundary."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import audioop
import wave

import numpy as np
from numpy.typing import NDArray

from .inference import ModelUnavailableError

AASIST_SAMPLE_RATE = 16_000
AASIST_WINDOW_SAMPLES = 64_600


@dataclass(frozen=True, slots=True)
class DecodedWaveform:
    waveform_mono: NDArray[np.float32]
    sample_rate: int
    source_sample_rate: int
    source_channels: int
    duration_seconds: float


def decode_wav_mono_16k(path: str | Path,
                        max_duration_seconds: int = 1800) -> DecodedWaveform:
    """Decode bounded uncompressed PCM WAV to mono float32 16 kHz.

    The function accepts PCM widths 8/16/24/32 bits, 1..8 channels, and uses
    Python 3.11's standard-library `audioop.ratecv` for explicit conversion to
    16 kHz. It does not decode audio embedded in a video container. Unsupported
    WAV encodings and excessive durations fail with `ValueError`.
    """
    if isinstance(max_duration_seconds, bool) or not isinstance(max_duration_seconds, int) or max_duration_seconds <= 0:
        raise ValueError("max_duration_seconds must be a positive integer")
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Audio WAV not found: {source}")
    try:
        with wave.open(str(source), "rb") as stream:
            channels = stream.getnchannels()
            width = stream.getsampwidth()
            rate = stream.getframerate()
            count = stream.getnframes()
            if stream.getcomptype() != "NONE":
                raise ValueError("audio WAV must contain uncompressed PCM")
            if channels < 1 or channels > 8:
                raise ValueError("audio WAV must contain between 1 and 8 channels")
            if width not in (1, 2, 3, 4):
                raise ValueError("audio WAV PCM width must be 8, 16, 24, or 32 bits")
            if rate <= 0 or count <= 0:
                raise ValueError("audio WAV must have a positive sample rate and non-empty audio")
            if count > rate * max_duration_seconds:
                raise ValueError("audio WAV exceeds the configured duration limit")
            raw = stream.readframes(count)
    except (wave.Error, EOFError) as exc:
        raise ValueError(f"unreadable PCM WAV: {exc}") from exc

    expected_bytes = count * channels * width
    if len(raw) != expected_bytes:
        raise ValueError("audio WAV is truncated or has an invalid frame count")
    if rate != AASIST_SAMPLE_RATE:
        # WAV PCM 8-bit is unsigned while audioop expects signed linear PCM.
        if width == 1:
            raw = audioop.bias(raw, 1, -128)
            raw, _ = audioop.ratecv(raw, width, channels, rate, AASIST_SAMPLE_RATE, None)
            raw = audioop.bias(raw, 1, 128)
        else:
            raw, _ = audioop.ratecv(raw, width, channels, rate, AASIST_SAMPLE_RATE, None)
    if width == 1:
        samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 2:
        samples = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 3:
        octets = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        values = octets[:, 0] | (octets[:, 1] << 8) | (octets[:, 2] << 16)
        values = np.where(values & 0x800000, values - 0x1000000, values)
        samples = values.astype(np.float32) / 8388608.0
    else:
        samples = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    if samples.size % channels:
        raise ValueError("decoded PCM sample count is not divisible by channel count")
    mono = samples.reshape(-1, channels).mean(axis=1, dtype=np.float32)
    mono = np.ascontiguousarray(np.clip(mono, -1.0, 1.0), dtype=np.float32)
    if mono.size == 0 or not np.isfinite(mono).all():
        raise ValueError("decoded audio is empty or contains invalid samples")
    return DecodedWaveform(mono, AASIST_SAMPLE_RATE, rate, channels,
                           float(mono.size / AASIST_SAMPLE_RATE))


def prepare_aasist_waveform(
    waveform_mono: NDArray[np.float32], sample_rate: int
) -> NDArray[np.float32]:
    """Validate and prepare the deterministic AASIST evaluation window.

    Input must already be decoded, downmixed to mono, and resampled by the
    caller to 16 kHz. AASIST uses the first 64,600 samples when the waveform is
    longer, and repeats short non-empty waveforms to fill that window. No
    resampling or channel mixing is performed here.
    """
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, int):
        raise ValueError("sample_rate must be the integer 16000")
    if sample_rate != AASIST_SAMPLE_RATE:
        raise ValueError("AASIST requires mono audio resampled to 16000 Hz")
    if not isinstance(waveform_mono, np.ndarray):
        raise ValueError("waveform_mono must be a NumPy float32 array")
    if waveform_mono.dtype != np.float32 or waveform_mono.ndim != 1:
        raise ValueError("waveform_mono must be a one-dimensional float32 array")
    if waveform_mono.size == 0:
        raise ValueError("waveform_mono must contain at least one sample")
    if not np.isfinite(waveform_mono).all():
        raise ValueError("waveform_mono must contain only finite samples")
    if np.any(waveform_mono < -1.0) or np.any(waveform_mono > 1.0):
        raise ValueError("waveform_mono samples must be in [-1, 1]")

    if waveform_mono.size >= AASIST_WINDOW_SAMPLES:
        return np.ascontiguousarray(waveform_mono[:AASIST_WINDOW_SAMPLES])
    repeats = (AASIST_WINDOW_SAMPLES + waveform_mono.size - 1) // waveform_mono.size
    return np.ascontiguousarray(np.tile(waveform_mono, repeats)[:AASIST_WINDOW_SAMPLES])


class VoiceInferenceBackend(Protocol):
    """Contract for a real waveform anti-spoof model.

    Input is mono, contiguous float32 PCM shaped ``(samples,)`` with finite
    amplitudes in ``[-1, 1]`` and the backend's explicitly declared native
    sample rate. Callers own decoding, channel downmixing and resampling; the
    backend must reject a wrong rate rather than silently resampling. Output
    is one finite spoof-probability scalar in ``[0, 1]``.
    """

    @property
    def required_sample_rate(self) -> int:
        """Configured native sample rate expected by this backend."""
        ...

    def predict_spoof_probability(self, waveform_mono: NDArray[np.float32],
                                  sample_rate: int) -> float:
        """Return the probability that the supplied audio is spoofed."""
        ...


class VoiceAntiSpoofDetector:
    """Fail-closed backend used until a real, licensed model is configured."""

    @property
    def required_sample_rate(self) -> int:
        raise ModelUnavailableError("No voice model is configured; required sample rate is unknown.")

    def predict_spoof_probability(self, waveform_mono: NDArray[np.float32],
                                  sample_rate: int) -> float:
        raise ModelUnavailableError(
            "No voice anti-spoof model is configured; no prediction was produced."
        )
