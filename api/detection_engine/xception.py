"""DeepfakeBench Xception checkpoint adapter.

The backbone follows DeepfakeBench's ``training/networks/xception.py`` and
``xception.yaml``. Xception is loaded lazily by importing this module, so the
FastAPI upload path does not acquire a PyTorch dependency.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Protocol, Sequence

import numpy as np
from numpy.typing import NDArray
import torch
from torch import nn
from torch.nn import functional as F

from .aggregation import aggregate_frame_scores
from .frames import SampledFrame, SampledVideo, preprocess_frame
from .face_crop import align_face_from_landmarks
from .landmarks import LandmarkFrame


class SeparableConv2d(nn.Module):
    def __init__(self, in_channels: int, out_channels: int, kernel_size: int = 1,
                 stride: int = 1, padding: int = 0, bias: bool = False) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(in_channels, in_channels, kernel_size, stride,
                               padding, groups=in_channels, bias=bias)
        self.pointwise = nn.Conv2d(in_channels, out_channels, 1, bias=bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.pointwise(self.conv1(x))


class XceptionBlock(nn.Module):
    def __init__(self, in_filters: int, out_filters: int, reps: int,
                 strides: int = 1, start_with_relu: bool = True,
                 grow_first: bool = True) -> None:
        super().__init__()
        self.skip = None
        self.skipbn = None
        if out_filters != in_filters or strides != 1:
            self.skip = nn.Conv2d(in_filters, out_filters, 1, stride=strides, bias=False)
            self.skipbn = nn.BatchNorm2d(out_filters)
        layers: list[nn.Module] = []
        filters = in_filters
        if grow_first:
            layers.extend([nn.ReLU(inplace=not start_with_relu),
                           SeparableConv2d(in_filters, out_filters, 3, padding=1),
                           nn.BatchNorm2d(out_filters)])
            filters = out_filters
        for _ in range(reps - 1):
            layers.extend([nn.ReLU(inplace=True),
                           SeparableConv2d(filters, filters, 3, padding=1),
                           nn.BatchNorm2d(filters)])
        if not grow_first:
            layers.extend([nn.ReLU(inplace=True),
                           SeparableConv2d(in_filters, out_filters, 3, padding=1),
                           nn.BatchNorm2d(out_filters)])
        if not start_with_relu and layers:
            layers = layers[1:]
        if strides != 1:
            layers.append(nn.MaxPool2d(3, strides, 1))
        self.rep = nn.Sequential(*layers)

    def forward(self, inp: torch.Tensor) -> torch.Tensor:
        residual = inp
        if self.skip is not None:
            residual = self.skipbn(self.skip(inp))
        return self.rep(inp) + residual


class DeepfakeBenchXception(nn.Module):
    """Xception configured with DeepfakeBench's ``mode=original`` classifier."""

    def __init__(self) -> None:
        super().__init__()
        self.num_classes = 2
        self.mode = "original"
        self.conv1 = nn.Conv2d(3, 32, 3, 2, 0, bias=False)
        self.bn1 = nn.BatchNorm2d(32)
        self.relu = nn.ReLU(inplace=True)
        self.conv2 = nn.Conv2d(32, 64, 3, bias=False)
        self.bn2 = nn.BatchNorm2d(64)
        self.block1 = XceptionBlock(64, 128, 2, 2, False, True)
        self.block2 = XceptionBlock(128, 256, 2, 2, True, True)
        self.block3 = XceptionBlock(256, 728, 2, 2, True, True)
        self.block4 = XceptionBlock(728, 728, 3)
        self.block5 = XceptionBlock(728, 728, 3)
        self.block6 = XceptionBlock(728, 728, 3)
        self.block7 = XceptionBlock(728, 728, 3)
        self.block8 = XceptionBlock(728, 728, 3)
        self.block9 = XceptionBlock(728, 728, 3)
        self.block10 = XceptionBlock(728, 728, 3)
        self.block11 = XceptionBlock(728, 728, 3)
        self.block12 = XceptionBlock(728, 1024, 2, 2, True, False)
        self.conv3 = SeparableConv2d(1024, 1536, 3, padding=1)
        self.bn3 = nn.BatchNorm2d(1536)
        self.conv4 = SeparableConv2d(1536, 2048, 3, padding=1)
        self.bn4 = nn.BatchNorm2d(2048)
        self.last_linear = nn.Linear(2048, 2)
        self.adjust_channel = nn.Sequential(
            nn.Conv2d(2048, 512, 1), nn.BatchNorm2d(512), nn.ReLU(inplace=False)
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.relu(self.bn1(self.conv1(x)))
        x = self.relu(self.bn2(self.conv2(x)))
        for block in (self.block1, self.block2, self.block3, self.block4,
                      self.block5, self.block6, self.block7, self.block8,
                      self.block9, self.block10, self.block11, self.block12):
            x = block(x)
        x = self.relu(self.bn3(self.conv3(x)))
        x = self.bn4(self.conv4(x))
        x = self.relu(x)
        x = F.adaptive_avg_pool2d(x, (1, 1)).flatten(1)
        return self.last_linear(x)


class FaceCropProvider(Protocol):
    """Return one RGB face crop using shared face/landmark results, or None."""

    def __call__(self, frame: SampledFrame) -> Optional[NDArray[np.uint8]]: ...


@dataclass(frozen=True, slots=True)
class VideoXceptionResult:
    frame_indices: tuple[int, ...]
    frame_fake_probabilities: tuple[float, ...]
    video_fake_probability: float


def preprocess_xception_face(face_rgb: NDArray[np.uint8]) -> NDArray[np.float32]:
    """Resize an already aligned RGB uint8 face crop to contiguous NCHW input.

    Face detection, alignment, and crop selection are intentionally outside
    this function. This follows DeepfakeBench's 256px cubic resize and 0.5/0.5
    normalization; callers must supply the face crop expected by the model.
    """
    hwc = preprocess_frame(face_rgb, size=256)
    return np.ascontiguousarray(np.transpose(hwc, (2, 0, 1)), dtype=np.float32)


class XceptionFaceDetector:
    """CPU/GPU-selectable strict loader for ``xception_best.pth``.

    DeepfakeBench's detector returns softmax(logits)[:, 1] as the positive
    fake-class probability. No partial or non-strict state-dict load is used.
    """

    fake_class_index = 1

    def __init__(self, model: nn.Module, device: torch.device) -> None:
        self.model = model.to(device).eval()
        self.device = device

    @classmethod
    def load(cls, checkpoint: str | Path,
             device: str | torch.device = "cpu") -> "XceptionFaceDetector":
        path = Path(checkpoint)
        if not path.is_file():
            raise FileNotFoundError(f"Xception checkpoint not found: {path}")
        resolved_device = torch.device(device)
        model = nn.Module()
        model.add_module("backbone", DeepfakeBenchXception())
        state = torch.load(path, map_location="cpu", weights_only=True)
        if not isinstance(state, dict) or not state or not all(
            isinstance(key, str) and isinstance(value, torch.Tensor)
            for key, value in state.items()
        ):
            raise ValueError("Xception checkpoint must be a tensor-only state dict")
        model.load_state_dict(state, strict=True)
        return cls(model, resolved_device)

    def predict_fake_probabilities(self, batch_nchw: NDArray[np.float32]) -> NDArray[np.float32]:
        if not isinstance(batch_nchw, np.ndarray) or batch_nchw.dtype != np.float32:
            raise ValueError("batch_nchw must be a float32 NumPy array")
        if batch_nchw.ndim != 4 or batch_nchw.shape[0] <= 0 or batch_nchw.shape[1:] != (3, 256, 256):
            raise ValueError("batch_nchw must have shape (B, 3, 256, 256)")
        if not np.isfinite(batch_nchw).all() or np.any(batch_nchw < -1) or np.any(batch_nchw > 1):
            raise ValueError("batch_nchw values must be finite and in [-1, 1]")
        tensor = torch.from_numpy(np.ascontiguousarray(batch_nchw)).to(self.device)
        with torch.inference_mode():
            logits = self.model.backbone(tensor)
            probabilities = torch.softmax(logits, dim=1)[:, self.fake_class_index]
        result = probabilities.detach().cpu().numpy().astype(np.float32, copy=False)
        if result.shape != (batch_nchw.shape[0],) or not np.isfinite(result).all() or np.any((result < 0) | (result > 1)):
            raise RuntimeError("Xception returned invalid fake-class probabilities")
        return result

    def predict_face_crops(self, face_crops_rgb: Sequence[NDArray[np.uint8]],
                           batch_size: int = 4) -> list[float]:
        if not face_crops_rgb:
            raise ValueError("at least one face crop is required")
        if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
            raise ValueError("batch_size must be a positive integer")
        prepared = [preprocess_xception_face(crop) for crop in face_crops_rgb]
        scores: list[float] = []
        for start in range(0, len(prepared), batch_size):
            batch = np.stack(prepared[start:start + batch_size]).astype(np.float32, copy=False)
            scores.extend(float(x) for x in self.predict_fake_probabilities(batch))
        return scores

    def aggregate_video_scores(self, frame_scores: Sequence[float]) -> float:
        """Mean fake probability; engineering summary, not calibrated video confidence."""
        return aggregate_frame_scores(frame_scores)

    def predict_sampled_video(self, video: SampledVideo,
                              face_crop_provider: FaceCropProvider) -> VideoXceptionResult:
        """Score face crops from existing FPI frames without decoding again.

        The provider can reuse previously computed MediaPipe landmarks. Frames
        with no detected face are omitted; a video with no valid crop fails.
        """
        if not isinstance(video, SampledVideo):
            raise ValueError("video must be a SampledVideo FPI result")
        if not callable(face_crop_provider):
            raise ValueError("face_crop_provider must be callable")
        indices: list[int] = []
        crops: list[NDArray[np.uint8]] = []
        for frame in video.frames:
            crop = face_crop_provider(frame)
            if crop is None:
                continue
            if not isinstance(crop, np.ndarray) or crop.dtype != np.uint8:
                raise ValueError("face crop provider must return RGB uint8 HWC arrays or None")
            indices.append(frame.frame_index)
            crops.append(crop)
        if not crops:
            raise ValueError("no face crops were provided for the sampled video")
        scores = self.predict_face_crops(crops)
        return VideoXceptionResult(tuple(indices), tuple(scores),
                                   self.aggregate_video_scores(scores))

    def predict_sampled_video_with_landmarks(
        self, video: SampledVideo, landmark_frames: Sequence[LandmarkFrame]
    ) -> VideoXceptionResult:
        """Run aligned Xception inference from a matching shared landmark pass.

        Landmark results must correspond one-for-one and in order to the FPI
        frames. Frames without a face are skipped; no second face detector or
        video decode is run. A video with no usable landmarks fails closed.
        """
        if not isinstance(video, SampledVideo):
            raise ValueError("video must be a SampledVideo FPI result")
        if len(landmark_frames) != len(video.frames):
            raise ValueError("landmark results must correspond to every FPI frame")
        for frame, landmarks in zip(video.frames, landmark_frames):
            if (not isinstance(landmarks, LandmarkFrame) or
                    landmarks.frame_index != frame.frame_index or
                    landmarks.timestamp_seconds != frame.timestamp_seconds):
                raise ValueError("landmark indices/timestamps must exactly match FPI frame order")

        by_index = {item.frame_index: item for item in landmark_frames}

        def crop_provider(frame: SampledFrame) -> Optional[NDArray[np.uint8]]:
            item = by_index[frame.frame_index]
            if not item.faces:
                return None
            return align_face_from_landmarks(frame.rgb, item.faces[0].points_xyz)

        return self.predict_sampled_video(video, crop_provider)
