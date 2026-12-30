"""Typed video inference boundary with an explicitly unavailable backend."""

from typing import Protocol

import numpy as np
from numpy.typing import NDArray

Float32Array = NDArray[np.float32]


class ModelUnavailableError(RuntimeError):
    """Raised when inference was requested without a usable trained model."""


class VideoInferenceBackend(Protocol):
    """Contract for a real frame-batch fake-probability model.

    Input is a contiguous float32 NCHW batch shaped ``(B, 3, H, W)`` with
    RGB channels normalized to ``[-1, 1]``. The caller owns preprocessing and
    batching. The backend owns device selection/transfers and must return one
    finite fake-class probability in ``[0, 1]`` per batch item, as float32
    shape ``(B,)``. The backend must expose the checkpoint's fake class index
    explicitly; callers must not assume a class ordering.
    """

    @property
    def fake_class_index(self) -> int:
        """Index in checkpoint logits mapped to the fake class."""
        ...

    def predict_fake_probabilities(self, batch_nchw: Float32Array) -> Float32Array:
        """Return fake-class probabilities, one per input frame."""
        ...


class VideoDetector:
    """Fail-closed backend used until a real checkpoint-backed model exists."""

    @property
    def fake_class_index(self) -> int:
        raise ModelUnavailableError("No checkpoint is configured; fake class index is unknown.")

    def predict_fake_probabilities(self, batch_nchw: Float32Array) -> Float32Array:
        raise ModelUnavailableError(
            "No pretrained video detector is configured; no prediction was produced."
        )

    def predict_fake_probability(self, frame_rgb_normalized: Float32Array) -> float:
        """Legacy single-frame entry point; remains unavailable and fail-closed."""
        raise ModelUnavailableError(
            "No pretrained video detector is configured; no prediction was produced."
        )
