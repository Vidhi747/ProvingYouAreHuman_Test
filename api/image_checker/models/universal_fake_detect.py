"""UniversalFakeDetect adapter (optional, lazily loadable).

Stage 6: loads separate local CLIP ViT-L/14 backbone weights and UFD
linear FC-head weights (768 -> 1), runs CPU-only inference with a sigmoid
output, and reports uncalibrated output with confidence=None.
No network access and no weight downloads happen here.
"""

from __future__ import annotations

import math
import threading
import warnings
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from api.image_checker.schemas import DetectorOutput

CLIP_MEAN = (0.48145466, 0.4578275, 0.40821073)
CLIP_STD = (0.26862954, 0.26130258, 0.27577711)
INPUT_SIZE = 224
_SUPPORTED_DEVICES = ("cpu",)

_MODEL_CACHE: dict[tuple[str, str, str], Any] = {}
_KEY_LOCKS: dict[tuple[str, str, str], threading.Lock] = {}
_CACHE_LOCK = threading.Lock()

# Supported (weight, bias) key pairs.
# The official UniversalFakeDetect checkpoint (pretrained_weights/fc_weights.pth)
# is loaded with `model.fc.load_state_dict(state_dict)`, so its keys are the
# bare `weight` and `bias`.
_HEAD_KEY_PAIRS: tuple[tuple[str, str], ...] = (
    ("weight", "bias"),
    ("head.weight", "head.bias"),
    ("fc.weight", "fc.bias"),
    ("linear.weight", "linear.bias"),
)
# Repository root, used to resolve relative weight paths in config.
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
# Non-parameter config entries stripped by clip.model.build_model.
_CONFIG_KEYS = ("input_resolution", "context_length", "vocab_size")


def _validate_device(device: str) -> str:
    """Validate and normalize the configured device.

    Stage 6 supports CPU inference only. Unsupported devices are rejected
    explicitly rather than silently falling back to CPU.
    """
    normalized = (device or "").strip().lower()
    if normalized not in _SUPPORTED_DEVICES:
        raise ValueError(
            f"Unsupported device {device!r} for UniversalFakeDetect; "
            f"supported devices: {list(_SUPPORTED_DEVICES)}."
        )
    return normalized


def _cache_key(backbone_weights_path: str, fc_weights_path: str, device: str) -> tuple[str, str, str]:
    normalized_device = _validate_device(device)
    return (
        str(Path(backbone_weights_path).resolve()),
        str(Path(fc_weights_path).resolve()),
        normalized_device,
    )


def _resolve_weights_path(path: str) -> Path:
    """Resolve a configured weight path, relative to the repository root."""
    candidate = Path(path).expanduser()
    if candidate.is_absolute():
        return candidate
    return _PROJECT_ROOT / candidate


def _center_crop(image: Any, size: int = INPUT_SIZE) -> Any:
    """Convert to RGB and center-crop to (size, size), as the official code does.

    The official reference (validate.py, RealFakeDataset) uses:
        Compose([CenterCrop(224), ToTensor(), Normalize(CLIP mean/std)])
    There is no resize step, so the image keeps its scale. Smaller images are
    zero-padded to `size`, exactly as torchvision's CenterCrop does.
    """
    from PIL import Image
    from torchvision.transforms.functional import center_crop

    if not isinstance(image, Image.Image):
        raise TypeError(f"Expected a PIL.Image, got {type(image).__name__}")
    if size <= 0:
        raise ValueError(f"Invalid target size: {size}.")
    return center_crop(image.convert("RGB"), [size, size])


def _load_torchscript_state_dict(path: Path) -> dict[str, Any]:
    """Read a TorchScript archive and return its state dict."""
    import torch

    load_fn = getattr(torch.jit, "load", None)
    if load_fn is not None:
        module = load_fn(str(path), map_location="cpu")
        return dict(module.state_dict())
    from torch.jit._serialization import load as _serialization_load

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        module = _serialization_load(str(path), map_location="cpu")
    return dict(module.state_dict())


def _torch_load_cpu(path: Path) -> Any:
    import torch

    try:
        return torch.load(str(path), map_location="cpu", weights_only=True)
    except TypeError:
        # Older torch without weights_only.
        return torch.load(str(path), map_location="cpu")


def _extract_state_dict(weights_path: str, *, allow_torchscript: bool = True) -> dict[str, Any]:
    """Load and validate a non-empty state dict from a local checkpoint file."""
    import torch

    path = Path(weights_path)
    ts_error: Exception | None = None
    state: Any = None
    if allow_torchscript and zipfile.is_zipfile(path):
        try:
            state = _load_torchscript_state_dict(path)
        except Exception as exc:
            # Not a TorchScript archive (e.g. a plain torch.save zip); fall
            # through to torch.load and report both errors if that also fails.
            ts_error = exc
    if state is None:
        try:
            loaded = _torch_load_cpu(path)
        except Exception as exc:
            if ts_error is not None:
                raise ValueError(
                    f"Failed to load checkpoint {path} as TorchScript "
                    f"({type(ts_error).__name__}: {ts_error}) or state dict "
                    f"({type(exc).__name__}: {exc})."
                ) from exc
            raise
        if isinstance(loaded, torch.nn.Module):
            state = loaded.state_dict()
        else:
            state = loaded
    if not isinstance(state, Mapping):
        raise ValueError(
            f"Malformed checkpoint {path}: expected a mapping/state dict, "
            f"got {type(state).__name__}."
        )
    if not state:
        raise ValueError(f"Malformed checkpoint {path}: state dict is empty.")
    return dict(state)


def _select_fc_head_pair(fc_state_dict: Mapping[str, Any]) -> tuple[str, str]:
    """Select the single supported (weight_key, bias_key) pair from an FC state dict."""
    complete_pairs = [
        (w_key, b_key)
        for w_key, b_key in _HEAD_KEY_PAIRS
        if w_key in fc_state_dict and b_key in fc_state_dict
    ]
    if len(complete_pairs) > 1:
        raise ValueError(
            f"Ambiguous UFD FC head checkpoint: found multiple supported key pairs "
            f"{complete_pairs}."
        )
    if len(complete_pairs) == 1:
        return complete_pairs[0]
    for w_key, b_key in _HEAD_KEY_PAIRS:
        if w_key in fc_state_dict and b_key not in fc_state_dict:
            raise ValueError(f"UFD FC head bias not found ({b_key} missing).")
    found_keys = sorted(str(k) for k in fc_state_dict.keys())
    raise ValueError(
        "Unsupported UFD FC head checkpoint format: "
        f"found keys {found_keys}; expected one of {list(_HEAD_KEY_PAIRS)}."
    )


def _load_fc_head(fc_state_dict: Mapping[str, Any], in_features: int) -> Any:
    """Load and validate the linear FC head (out=1, in=in_features)."""
    import torch

    if not isinstance(fc_state_dict, Mapping) or not fc_state_dict:
        raise ValueError("UFD FC head checkpoint must be a non-empty mapping.")
    weight_key, bias_key = _select_fc_head_pair(fc_state_dict)
    weight = fc_state_dict[weight_key]
    bias = fc_state_dict[bias_key]
    if not hasattr(weight, "shape") or not hasattr(bias, "shape"):
        raise ValueError("UFD FC head weight and bias must be tensors.")
    if tuple(weight.shape) != (1, in_features):
        raise ValueError(
            f"UFD FC head weight must have shape (1, {in_features}), "
            f"got {tuple(weight.shape)}."
        )
    if tuple(bias.shape) != (1,):
        raise ValueError(
            f"UFD FC head bias must have shape (1,), got {tuple(bias.shape)}."
        )
    weight_tensor = weight.detach().clone().float()
    bias_tensor = bias.detach().clone().float().reshape(1)
    if not bool(torch.isfinite(weight_tensor).all()) or not bool(torch.isfinite(bias_tensor).all()):
        raise ValueError("UFD FC head parameters contain non-finite values.")
    head = torch.nn.Linear(in_features, 1)
    head.weight.data = weight_tensor
    head.bias.data = bias_tensor
    head.eval()
    return head


class _UfdModel:
    """CPU inference wrapper: CLIP ViT-L/14 encoder, linear FC head, sigmoid."""

    def __init__(self, clip_model: Any, head: Any, *, device: str = "cpu") -> None:
        self._device = _validate_device(device)
        self._clip_model = clip_model
        self._head = head

    def predict(self, image_tensor: Any) -> float:
        import torch

        with torch.no_grad():
            tensor = image_tensor.to(self._device)
            features = self._clip_model.encode_image(tensor)
            logits = self._head(features)
            prob = float(torch.sigmoid(logits).item())
        if not math.isfinite(prob):
            raise ValueError("UniversalFakeDetect model returned a non-finite probability.")
        return prob


def _build_model(
    backbone_state_dict: Mapping[str, Any],
    fc_state_dict: Mapping[str, Any],
    *,
    device: str = "cpu",
) -> Any:
    """Build the UFD model from separate backbone and FC-head state dicts."""
    import clip.model as clip_model

    normalized_device = _validate_device(device)
    if not isinstance(backbone_state_dict, Mapping) or not backbone_state_dict:
        raise ValueError("CLIP backbone checkpoint must be a non-empty mapping.")
    if not isinstance(fc_state_dict, Mapping) or not fc_state_dict:
        raise ValueError("UFD FC head checkpoint must be a non-empty mapping.")

    backbone_copy = dict(backbone_state_dict)
    for key in _CONFIG_KEYS:
        backbone_copy.pop(key, None)
    if not any(str(k).startswith("visual.") for k in backbone_copy):
        raise ValueError(
            "Malformed CLIP backbone checkpoint: missing visual encoder parameters."
        )

    model = clip_model.build_model(backbone_copy)
    # build_model() may convert weights to fp16; CPU inference needs float32.
    model.float()
    model.eval()
    model.to(normalized_device)

    visual = getattr(model, "visual", None)
    in_features = int(getattr(visual, "output_dim", 0) or 0) if visual is not None else 0
    if in_features <= 0:
        raise ValueError("Could not determine the ViT-L/14 projected embedding dimension.")

    head = _load_fc_head(fc_state_dict, in_features)
    head.to(normalized_device)
    head.eval()
    return _UfdModel(model, head, device=normalized_device)


def _load_model(backbone_weights_path: str, fc_weights_path: str, *, device: str = "cpu") -> Any:
    """Load (and cache thread-safely) the UFD model for the given artifacts and device."""
    normalized_device = _validate_device(device)
    key = _cache_key(backbone_weights_path, fc_weights_path, normalized_device)
    with _CACHE_LOCK:
        cached = _MODEL_CACHE.get(key)
        if cached is not None:
            return cached
        key_lock = _KEY_LOCKS.get(key)
        if key_lock is None:
            key_lock = threading.Lock()
            _KEY_LOCKS[key] = key_lock

    with key_lock:
        with _CACHE_LOCK:
            cached = _MODEL_CACHE.get(key)
            if cached is not None:
                return cached
        backbone_state = _extract_state_dict(backbone_weights_path, allow_torchscript=True)
        fc_state = _extract_state_dict(fc_weights_path, allow_torchscript=False)
        model = _build_model(backbone_state, fc_state, device=normalized_device)
        with _CACHE_LOCK:
            _MODEL_CACHE[key] = model
        return model


def _preprocess_image(image: Any) -> Any:
    """Convert a PIL image to a normalized (1, 3, 224, 224) float32 tensor.

    Uses the exact official UniversalFakeDetect test transform.
    """
    from torchvision.transforms import Normalize, ToTensor

    img = _center_crop(image, INPUT_SIZE)
    normalize = Normalize(mean=list(CLIP_MEAN), std=list(CLIP_STD))
    return normalize(ToTensor()(img)).unsqueeze(0)


@dataclass
class UniversalFakeDetectAdapter:
    name: str = "universal_fake_detect"
    enabled: bool = False
    arch: str = "CLIP:ViT-L/14"
    backbone_weights_path: str = ""
    fc_weights_path: str = ""
    device: str = "cpu"
    lazy_load: bool = True
    _model: Any = field(default=None, init=False, repr=False)
    _load_error: str | None = field(default=None, init=False, repr=False)

    def _validate_config(self) -> str | None:
        try:
            normalized_device = _validate_device(self.device)
        except ValueError as exc:
            self._load_error = str(exc)
            return None
        if not self.backbone_weights_path:
            self._load_error = "No backbone weights path configured."
            return None
        if not _resolve_weights_path(self.backbone_weights_path).is_file():
            self._load_error = f"Backbone weights file not found: {self.backbone_weights_path}"
            return None
        if not self.fc_weights_path:
            self._load_error = "No FC head weights path configured."
            return None
        if not _resolve_weights_path(self.fc_weights_path).is_file():
            self._load_error = f"FC head weights file not found: {self.fc_weights_path}"
            return None
        return normalized_device

    def is_available(self) -> bool:
        if not self.enabled:
            return False
        normalized_device = self._validate_config()
        if normalized_device is None:
            return False
        if self._model is None:
            self.load()
        return self._model is not None

    def load(self) -> None:
        if self._model is not None:
            return
        normalized_device = self._validate_config()
        if normalized_device is None:
            return
        try:
            model = _load_model(
                str(_resolve_weights_path(self.backbone_weights_path)),
                str(_resolve_weights_path(self.fc_weights_path)),
                device=normalized_device,
            )
        except Exception as exc:
            self._load_error = f"{type(exc).__name__}: {exc}"
            return
        self._model = model
        self._load_error = None

    def predict(self, image: Any) -> DetectorOutput:
        if not self.enabled:
            return DetectorOutput(
                name=self.name,
                available=False,
                score=None,
                confidence=0.0,
                reason="UniversalFakeDetect is disabled by configuration.",
                detail="Enable and configure local weights in config to use this model.",
            )
        if not self.is_available():
            reason = self._load_error or "UniversalFakeDetect is unavailable."
            return DetectorOutput(
                name=self.name,
                available=False,
                score=None,
                confidence=0.0,
                reason=reason,
                detail="Unavailable detectors are not treated as fake evidence.",
            )
        try:
            normalized_device = _validate_device(self.device)
            tensor = _preprocess_image(image)
            prob = float(self._model.predict(tensor))
            if not math.isfinite(prob):
                raise ValueError("Model returned a non-finite probability.")
            score = max(0.0, min(1.0, prob))
            return DetectorOutput(
                name=self.name,
                available=True,
                score=score,
                confidence=None,
                reason="UniversalFakeDetect inference completed.",
                detail="CLIP ViT-L/14 backbone with linear FC head (uncalibrated sigmoid output).",
                evidence={
                    "score_type": "uncalibrated_sigmoid_probability",
                    "calibrated": False,
                    "device": normalized_device,
                },
            )
        except Exception as exc:
            return DetectorOutput(
                name=self.name,
                available=False,
                score=None,
                confidence=0.0,
                reason="Detector inference failed.",
                detail=f"{type(exc).__name__}: {exc}",
            )
