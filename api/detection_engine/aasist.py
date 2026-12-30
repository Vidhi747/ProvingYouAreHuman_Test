"""AASIST checkpoint-backed voice anti-spoofing inference adapter."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from numpy.typing import NDArray
import torch

from .aasist_model import AASISTNetwork
from .audio import AASIST_SAMPLE_RATE, prepare_aasist_waveform
from .inference import ModelUnavailableError


class AASISTDetector:
    """Strict loader for AASIST.pth; class zero is spoof in official labels."""

    required_sample_rate = AASIST_SAMPLE_RATE
    spoof_class_index = 0

    def __init__(self, network: AASISTNetwork, device: torch.device) -> None:
        self.network = network.to(device).eval()
        self.device = device

    @classmethod
    def load(cls, checkpoint: str | Path, device: str | torch.device = "cpu") -> "AASISTDetector":
        path = Path(checkpoint)
        if not path.is_file():
            raise FileNotFoundError(f"AASIST checkpoint not found: {path}")
        try:
            state = torch.load(path, map_location="cpu", weights_only=True)
            if not isinstance(state, dict) or not state or not all(
                isinstance(k, str) and isinstance(v, torch.Tensor) for k, v in state.items()
            ):
                raise ValueError("AASIST checkpoint must be a tensor-only state dict")
            network = AASISTNetwork()
            network.load_state_dict(state, strict=True)
            return cls(network, torch.device(device))
        except Exception as exc:
            if isinstance(exc, (FileNotFoundError, ValueError)):
                raise
            raise ModelUnavailableError(f"AASIST checkpoint could not be safely loaded: {exc}") from exc

    def predict_spoof_probability(self, waveform_mono: NDArray[np.float32],
                                  sample_rate: int) -> float:
        prepared = prepare_aasist_waveform(waveform_mono, sample_rate)
        tensor = torch.from_numpy(prepared).unsqueeze(0).to(self.device)
        with torch.inference_mode():
            logits = self.network(tensor)
            if logits.shape != (1, 2) or not torch.isfinite(logits).all():
                raise RuntimeError("AASIST returned invalid class logits")
            score = torch.softmax(logits, dim=1)[0, self.spoof_class_index]
        result = float(score.cpu())
        if not np.isfinite(result) or not 0.0 <= result <= 1.0:
            raise RuntimeError("AASIST returned invalid spoof probability")
        return result
