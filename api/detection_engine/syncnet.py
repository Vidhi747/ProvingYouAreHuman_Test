"""SyncNet-v2 dual-stream model and fail-closed checkpoint adapter.

The network layer names and tensor shapes follow joonson/syncnet_python's
SyncNetModel.S so ``syncnet_v2.model`` can be loaded with a strict tensor-only
state dict. This layer reports embedding distances and temporal offsets, not a
deepfake probability.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from collections import deque
from typing import Iterable

import numpy as np
from numpy.typing import NDArray
import cv2
import torch
from torch import nn
from torch.nn import functional as F

from .frames import SampledFrame, SampledVideo


class SyncNetV2Network(nn.Module):
    """Official SyncNet-v2 audio and face sequence branches."""

    def __init__(self, embedding_size: int = 1024) -> None:
        super().__init__()
        self.netcnnaud = nn.Sequential(
            nn.Conv2d(1, 64, (3, 3), padding=1), nn.BatchNorm2d(64), nn.ReLU(True),
            nn.MaxPool2d((1, 1), (1, 1)),
            nn.Conv2d(64, 192, (3, 3), padding=1), nn.BatchNorm2d(192), nn.ReLU(True),
            nn.MaxPool2d((3, 3), (1, 2)),
            nn.Conv2d(192, 384, (3, 3), padding=1), nn.BatchNorm2d(384), nn.ReLU(True),
            nn.Conv2d(384, 256, (3, 3), padding=1), nn.BatchNorm2d(256), nn.ReLU(True),
            nn.Conv2d(256, 256, (3, 3), padding=1), nn.BatchNorm2d(256), nn.ReLU(True),
            nn.MaxPool2d((3, 3), (2, 2)),
            nn.Conv2d(256, 512, (5, 4)), nn.BatchNorm2d(512), nn.ReLU(),
        )
        self.netfcaud = nn.Sequential(
            nn.Linear(512, 512), nn.BatchNorm1d(512), nn.ReLU(),
            nn.Linear(512, embedding_size),
        )
        self.netfclip = nn.Sequential(
            nn.Linear(512, 512), nn.BatchNorm1d(512), nn.ReLU(),
            nn.Linear(512, embedding_size),
        )
        self.netcnnlip = nn.Sequential(
            nn.Conv3d(3, 96, (5, 7, 7), stride=(1, 2, 2)),
            nn.BatchNorm3d(96), nn.ReLU(True),
            nn.MaxPool3d((1, 3, 3), stride=(1, 2, 2)),
            nn.Conv3d(96, 256, (1, 5, 5), stride=(1, 2, 2), padding=(0, 1, 1)),
            nn.BatchNorm3d(256), nn.ReLU(True),
            nn.MaxPool3d((1, 3, 3), stride=(1, 2, 2), padding=(0, 1, 1)),
            nn.Conv3d(256, 256, (1, 3, 3), padding=(0, 1, 1)),
            nn.BatchNorm3d(256), nn.ReLU(True),
            nn.Conv3d(256, 256, (1, 3, 3), padding=(0, 1, 1)),
            nn.BatchNorm3d(256), nn.ReLU(True),
            nn.Conv3d(256, 256, (1, 3, 3), padding=(0, 1, 1)),
            nn.BatchNorm3d(256), nn.ReLU(True),
            nn.MaxPool3d((1, 3, 3), stride=(1, 2, 2)),
            nn.Conv3d(256, 512, (1, 6, 6)), nn.BatchNorm3d(512), nn.ReLU(True),
        )

    def forward_audio(self, mfcc_window: torch.Tensor) -> torch.Tensor:
        return self.netfcaud(self.netcnnaud(mfcc_window).flatten(1))

    def forward_face(self, face_window: torch.Tensor) -> torch.Tensor:
        return self.netfclip(self.netcnnlip(face_window).flatten(1))


@dataclass(frozen=True, slots=True)
class SyncNetResult:
    """Native SyncNet evidence. Offset unit is 25-fps video frames."""

    offset_frames: int
    minimum_distance: float
    confidence: float
    comparison_count: int


@dataclass(frozen=True, slots=True)
class SyncNetWindows:
    face_windows_bgr: NDArray[np.float32]  # (N, 3, 5, 224, 224), values 0..255
    audio_windows_mfcc: NDArray[np.float32]  # (N, 1, 13, 20)


class SyncNetV2:
    """Strict CPU-capable loader for pre-aligned SyncNet v2 input windows."""

    def __init__(self, network: SyncNetV2Network, device: torch.device) -> None:
        self.network = network.to(device).eval()
        self.device = device

    @classmethod
    def load(cls, checkpoint: str | Path,
             device: str | torch.device = "cpu") -> "SyncNetV2":
        path = Path(checkpoint)
        if not path.is_file():
            raise FileNotFoundError(f"SyncNet checkpoint not found: {path}")
        state = torch.load(path, map_location="cpu", weights_only=True)
        if not isinstance(state, dict) or not state or not all(
            isinstance(k, str) and isinstance(v, torch.Tensor) for k, v in state.items()
        ):
            raise ValueError("SyncNet checkpoint must be a tensor-only state dict")
        network = SyncNetV2Network()
        network.load_state_dict(state, strict=True)
        return cls(network, torch.device(device))

    @staticmethod
    def mfcc(audio_mono_16k: NDArray[np.float32]) -> NDArray[np.float32]:
        """Reference-compatible 13-coefficient MFCC features, 100 fps.

        Mirrors python_speech_features' defaults used by the reference runner:
        preemphasis .97, 25 ms Hamming windows, 10 ms step, 512-point FFT,
        26 mel filters, and 13 DCT coefficients. Input is normalized float32;
        it is scaled to int16 PCM units as in the reference ffmpeg/wavfile path.
        """
        if not isinstance(audio_mono_16k, np.ndarray) or audio_mono_16k.dtype != np.float32:
            raise ValueError("audio must be a mono float32 NumPy array")
        if audio_mono_16k.ndim != 1 or audio_mono_16k.size < 400:
            raise ValueError("audio must be mono and contain at least 25 ms at 16 kHz")
        if not np.isfinite(audio_mono_16k).all() or np.any(np.abs(audio_mono_16k) > 1):
            raise ValueError("audio samples must be finite and in [-1, 1]")
        signal = audio_mono_16k.astype(np.float64) * 32768.0
        emphasized = np.append(signal[0], signal[1:] - 0.97 * signal[:-1])
        frame_len, frame_step, nfft = 400, 160, 512
        nframes = 1 + int(np.ceil(max(0, len(emphasized) - frame_len) / frame_step))
        padded_len = (nframes - 1) * frame_step + frame_len
        padded = np.pad(emphasized, (0, max(0, padded_len - len(emphasized))))
        indices = np.arange(frame_len)[None, :] + frame_step * np.arange(nframes)[:, None]
        frames = padded[indices] * np.hamming(frame_len)[None, :]
        power = np.square(np.abs(np.fft.rfft(frames, nfft))) / nfft
        energy = np.log(np.maximum(power.sum(axis=1), 1e-12))
        mel_points = np.linspace(0, 2595 * np.log10(1 + 8000 / 700), 28)
        hz_points = 700 * (10 ** (mel_points / 2595) - 1)
        bins = np.floor((nfft + 1) * hz_points / 16000).astype(int)
        filters = np.zeros((26, nfft // 2 + 1), dtype=np.float64)
        for j in range(1, 27):
            left, center, right = bins[j - 1:j + 2]
            if center > left:
                filters[j - 1, left:center] = np.arange(center - left) / (center - left)
            if right > center:
                filters[j - 1, center:right] = np.arange(right - center, 0, -1) / (right - center)
        log_fbanks = np.log(np.maximum(power @ filters.T, 1e-12))
        # Orthonormal DCT-II for coefficients 0..12.
        n = np.arange(26, dtype=np.float64)
        k = np.arange(13, dtype=np.float64)[:, None]
        dct = np.cos(np.pi / 26 * (n + 0.5) * k)
        dct[0] *= 1 / np.sqrt(26)
        dct[1:] *= np.sqrt(2 / 26)
        coeffs = (log_fbanks @ dct.T).astype(np.float32)
        cepstral_index = np.arange(13, dtype=np.float64)
        lifter = 1 + (22 / 2) * np.sin(np.pi * cepstral_index / 22)
        coeffs *= lifter.astype(np.float32)[None, :]
        coeffs[:, 0] = energy.astype(np.float32)  # python_speech_features appendEnergy=True
        return np.ascontiguousarray(coeffs.T)

    @classmethod
    def prepare_windows(cls, face_crops_rgb: list[NDArray[np.uint8]] | tuple[NDArray[np.uint8], ...],
                        audio_mono_16k: NDArray[np.float32], source_fps: float) -> SyncNetWindows:
        """Create reference-layout SyncNet windows from one decoded face track.

        Face crops must already be matched to a single face identity, ordered
        at 25 fps and synchronous with the supplied mono 16 kHz audio. The
        caller owns decoding, downmixing, and resampling. MediaPipe landmarks
        or boxes can be reused by the crop provider; this function does no face
        detection and does not reopen/decode the video.
        """
        if not isinstance(source_fps, (int, float)) or not np.isfinite(source_fps) or abs(source_fps - 25.0) > 1e-3:
            raise ValueError("SyncNet v2 inputs must be sampled at 25 frames per second")
        if not face_crops_rgb:
            raise ValueError("face_crops_rgb must contain a continuous face track")
        frames: list[np.ndarray] = []
        for crop in face_crops_rgb:
            if not isinstance(crop, np.ndarray) or crop.dtype != np.uint8 or crop.ndim != 3 or crop.shape[2] != 3:
                raise ValueError("each face crop must be a non-empty RGB uint8 HWC image")
            if crop.shape[0] <= 0 or crop.shape[1] <= 0:
                raise ValueError("face crops must be non-empty")
            resized = cv2.resize(crop, (224, 224), interpolation=cv2.INTER_LINEAR)
            frames.append(np.ascontiguousarray(resized[:, :, ::-1]))  # reference uses cv2 BGR
        mfcc = cls.mfcc(audio_mono_16k)
        min_length = min(len(frames), int(audio_mono_16k.size) // 640)
        windows = min_length - 5
        if windows <= 0:
            raise ValueError("video/audio are too short; SyncNet needs at least five 25-fps frames")
        face_batch = np.stack([
            np.stack([frames[i + j] for j in range(5)], axis=0).transpose(3, 0, 1, 2)
            for i in range(windows)
        ]).astype(np.float32, copy=False)
        audio_batch = np.stack([
            mfcc[:, i * 4:i * 4 + 20][None, :, :] for i in range(windows)
        ]).astype(np.float32, copy=False)
        if audio_batch.shape[2:] != (13, 20):
            raise ValueError("audio is too short to form complete 20-frame MFCC windows")
        return SyncNetWindows(np.ascontiguousarray(face_batch), np.ascontiguousarray(audio_batch))

    @classmethod
    def prepare_sampled_video(cls, video: SampledVideo,
                              crop_provider,
                              audio_mono_16k: NDArray[np.float32]) -> SyncNetWindows:
        """Build windows from a complete 25 fps FPI pass and aligned audio.

        The provider is invoked once per already-decoded FPI frame and may
        reuse a shared face/landmark result. Sparse FPI output is rejected;
        interpolation or frame duplication would change the SyncNet evidence.
        Audio must start at the first frame timestamp and already be mono 16k.
        """
        if not isinstance(video, SampledVideo):
            raise ValueError("video must be a SampledVideo FPI result")
        if not callable(crop_provider):
            raise ValueError("crop_provider must be callable")
        if video.metadata.fps is None or abs(video.metadata.fps - 25.0) > 1e-3:
            raise ValueError("SyncNet requires a source video rate of 25 fps")
        frames = video.frames
        if len(frames) < 6 or any(b.frame_index != a.frame_index + 1 for a, b in zip(frames, frames[1:])):
            raise ValueError("SyncNet requires complete consecutive FPI frames; resample in a dedicated shared decode pass")
        crops = []
        for frame in frames:
            crop = crop_provider(frame)
            if crop is None:
                raise ValueError("SyncNet requires one continuous face track with a crop for every frame")
            crops.append(crop)
        return cls.prepare_windows(crops, audio_mono_16k, video.metadata.fps)

    def compare(self, face_windows: NDArray[np.float32],
                audio_windows: NDArray[np.float32], vshift: int = 15) -> SyncNetResult:
        """Estimate offset using aligned 5-frame faces and 20-frame MFCC windows."""
        if not isinstance(face_windows, np.ndarray) or face_windows.dtype != np.float32:
            raise ValueError("face_windows must be float32 NumPy input")
        if not isinstance(audio_windows, np.ndarray) or audio_windows.dtype != np.float32:
            raise ValueError("audio_windows must be float32 NumPy input")
        if face_windows.ndim != 5 or face_windows.shape[1:] != (3, 5, 224, 224):
            raise ValueError("face_windows shape must be (N, 3, 5, 224, 224)")
        if audio_windows.ndim != 4 or audio_windows.shape[1:] != (1, 13, 20):
            raise ValueError("audio_windows shape must be (N, 1, 13, 20)")
        if face_windows.shape[0] != audio_windows.shape[0] or face_windows.shape[0] <= 0:
            raise ValueError("face/audio windows must have equal nonzero batch lengths")
        if isinstance(vshift, bool) or not isinstance(vshift, int) or vshift < 0:
            raise ValueError("vshift must be a non-negative integer")
        if not np.isfinite(face_windows).all() or not np.isfinite(audio_windows).all():
            raise ValueError("SyncNet inputs must be finite")
        if np.any(face_windows < 0) or np.any(face_windows > 255):
            raise ValueError("SyncNet face input must contain BGR pixel values in [0, 255]")
        with torch.inference_mode():
            video = self.network.forward_face(torch.from_numpy(np.ascontiguousarray(face_windows)).to(self.device))
            audio = self.network.forward_audio(torch.from_numpy(np.ascontiguousarray(audio_windows)).to(self.device))
            padded_audio = F.pad(audio, (0, 0, vshift, vshift))
            distances = torch.stack([
                torch.linalg.vector_norm(video - padded_audio[index:index + len(video)], dim=1).mean()
                for index in range(2 * vshift + 1)
            ])
        values = distances.detach().cpu().numpy()
        index = int(values.argmin())
        offset = vshift - index
        minimum = float(values[index])
        confidence = float(np.median(values) - minimum)
        if not np.isfinite([minimum, confidence]).all() or minimum < 0:
            raise RuntimeError("SyncNet returned invalid distance evidence")
        return SyncNetResult(offset, minimum, confidence, face_windows.shape[0])

    def compare_crops(self, face_crops_rgb: Iterable[NDArray[np.uint8]],
                      audio_mono_16k: NDArray[np.float32], *,
                      expected_frame_count: int, vshift: int = 15,
                      batch_size: int = 8) -> SyncNetResult:
        """Run the reference offset calculation with bounded face-window batches.

        Input crops are consumed once and resized immediately. The method keeps
        224x224 uint8 frames and compact MFCC windows, never a full float32
        ``(N,3,5,224,224)`` tensor. Batch size changes memory use only; the
        per-lag distance remains the same global mean as :meth:`compare`.
        """
        if isinstance(expected_frame_count, bool) or not isinstance(expected_frame_count, int) or expected_frame_count < 6:
            raise ValueError("expected_frame_count must be an integer of at least six")
        if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
            raise ValueError("batch_size must be a positive integer")
        if isinstance(vshift, bool) or not isinstance(vshift, int) or vshift < 0:
            raise ValueError("vshift must be a non-negative integer")
        frames: list[NDArray[np.uint8]] = []
        for crop in face_crops_rgb:
            if len(frames) >= expected_frame_count:
                raise ValueError("crop iterator produced more frames than expected")
            if not isinstance(crop, np.ndarray) or crop.dtype != np.uint8 or crop.ndim != 3 or crop.shape[2] != 3 or not crop.size:
                raise ValueError("each face crop must be a non-empty RGB uint8 HWC image")
            resized = cv2.resize(crop, (224, 224), interpolation=cv2.INTER_LINEAR)
            frames.append(np.ascontiguousarray(resized[:, :, ::-1]))
        if len(frames) != expected_frame_count:
            raise ValueError("crop iterator did not produce every expected frame")
        mfcc = self.mfcc(audio_mono_16k)
        window_count = min(len(frames), int(audio_mono_16k.size) // 640) - 5
        if window_count <= 0:
            raise ValueError("video/audio are too short; SyncNet needs at least five 25-fps frames")
        audio_windows = np.stack([
            mfcc[:, i * 4:i * 4 + 20][None, :, :] for i in range(window_count)
        ]).astype(np.float32, copy=False)
        if audio_windows.shape[2:] != (13, 20):
            raise ValueError("audio is too short to form complete 20-frame MFCC windows")

        with torch.inference_mode():
            audio_embeddings = self.network.forward_audio(
                torch.from_numpy(np.ascontiguousarray(audio_windows)).to(self.device))
            padded_audio = F.pad(audio_embeddings, (0, 0, vshift, vshift))
            distance_sums = torch.zeros(2 * vshift + 1, dtype=torch.float64, device=self.device)
            for start in range(0, window_count, batch_size):
                stop = min(start + batch_size, window_count)
                batch = np.stack([
                    np.stack([frames[i + j] for j in range(5)], axis=0).transpose(3, 0, 1, 2)
                    for i in range(start, stop)
                ]).astype(np.float32, copy=False)
                video_embeddings = self.network.forward_face(torch.from_numpy(batch).to(self.device))
                for lag_index in range(2 * vshift + 1):
                    audio_slice = padded_audio[lag_index + start:lag_index + stop]
                    distance_sums[lag_index] += torch.linalg.vector_norm(
                        video_embeddings - audio_slice, dim=1).double().sum()
            distances = distance_sums / window_count
        values = distances.detach().cpu().numpy()
        index = int(values.argmin())
        minimum = float(values[index])
        margin = float(np.median(values) - minimum)
        if not np.isfinite([minimum, margin]).all() or minimum < 0:
            raise RuntimeError("SyncNet returned invalid distance evidence")
        return SyncNetResult(vshift - index, minimum, margin, window_count)
