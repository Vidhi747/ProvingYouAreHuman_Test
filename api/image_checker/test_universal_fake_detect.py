"""Tests for the UniversalFakeDetect adapter (Stage 6).

These tests are mocked: they do not require torch, torchvision, clip or
local model weights, and they do NOT prove actual AI-model inference.
Actual model inference tests (real CLIP ViT-L/14 + fc_weights.pth artifacts)
must be run separately in a compatible environment with local weights.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

try:
    import numpy as np  # noqa: F401
    _HAS_NUMPY = True
except Exception:
    np = None
    _HAS_NUMPY = False

try:
    import torch  # noqa: F401
    _HAS_TORCH = True
except Exception:
    _HAS_TORCH = False

try:
    import clip  # noqa: F401
    _HAS_CLIP = True
except Exception:
    _HAS_CLIP = False

try:
    from PIL import Image
    _HAS_PIL = True
except Exception:
    Image = None
    _HAS_PIL = False

import api.image_checker.models.universal_fake_detect as ufd_module
from api.image_checker.models.universal_fake_detect import (
    UniversalFakeDetectAdapter,
    _compute_resize_size,
    _resize_and_center_crop,
)
from api.image_checker.schemas import DetectorOutput, SignalResult
from api.image_checker.scoring import aggregate_results

CLIP_MEAN = (0.48145466, 0.4578275, 0.40821073)
CLIP_STD = (0.26862954, 0.26130258, 0.27577711)


def _dummy_file(suffix: str = ".pt") -> str:
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    return path


def _has_ml_deps() -> bool:
    return _HAS_TORCH and _HAS_CLIP


def _preprocess_available() -> bool:
    return _HAS_TORCH and _HAS_PIL


def _gray_image(size, color=(128, 128, 128)):
    return Image.new("RGB", size, color=color)


def _gradient_image(size: tuple[int, int]):
    """Create a non-uniform RGB image so resize/crop bugs are visible."""
    width, height = size
    img = Image.new("RGB", (width, height))
    pixels = img.load()
    for y in range(height):
        for x in range(width):
            r = int((x * 255) / max(1, width - 1))
            g = int((y * 255) / max(1, height - 1))
            b = (x + y) % 256
            pixels[x, y] = (r, g, b)
    return img


class _FakeTensor:
    """Minimal tensor stand-in for testing checkpoint validation without torch."""

    def __init__(self, shape: tuple[int, ...], finite: bool = True) -> None:
        self.shape = tuple(shape)
        self._finite = finite

    def detach(self) -> "_FakeTensor":
        return self

    def clone(self) -> "_FakeTensor":
        return self

    def float(self) -> "_FakeTensor":
        return self

    def reshape(self, *shape: int) -> "_FakeTensor":
        return _FakeTensor(shape, finite=self._finite)


class _FakeBoolResult:
    def __init__(self, value: bool) -> None:
        self._value = value

    def all(self) -> bool:
        return self._value


class _FakeLinear:
    def __init__(self, in_features: int, out_features: int) -> None:
        self.in_features = in_features
        self.out_features = out_features
        self.weight = types.SimpleNamespace(data=None)
        self.bias = types.SimpleNamespace(data=None)
        self.eval_called = False

    def eval(self) -> "_FakeLinear":
        self.eval_called = True
        return self

    def to(self, device: str) -> "_FakeLinear":
        self.device = device
        return self


def _fake_torch_module(*, load_return=None) -> types.SimpleNamespace:
    def _isfinite(tensor: _FakeTensor) -> _FakeBoolResult:
        return _FakeBoolResult(bool(getattr(tensor, "_finite", True)))

    def _load(*args, **kwargs):
        return load_return

    nn_mod = types.SimpleNamespace(Linear=_FakeLinear, Module=type("FakeModule", (), {}))
    return types.SimpleNamespace(nn=nn_mod, isfinite=_isfinite, load=_load)


class UniversalFakeDetectAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        with ufd_module._CACHE_LOCK:
            ufd_module._MODEL_CACHE.clear()
            ufd_module._KEY_LOCKS.clear()

    def tearDown(self) -> None:
        with ufd_module._CACHE_LOCK:
            ufd_module._MODEL_CACHE.clear()
            ufd_module._KEY_LOCKS.clear()

    def test_disabled_by_default(self):
        adapter = UniversalFakeDetectAdapter()
        self.assertFalse(adapter.is_available())
        out = adapter.predict(None)
        self.assertFalse(out.available)
        self.assertIsNone(out.score)
        self.assertEqual(out.confidence, 0.0)
        self.assertIn("disabled by configuration", out.reason)

    def test_missing_backbone_weights_path(self):
        fc_path = _dummy_file(".pth")
        try:
            adapter = UniversalFakeDetectAdapter(
                enabled=True,
                backbone_weights_path="",
                fc_weights_path=fc_path,
            )
            self.assertFalse(adapter.is_available())
            out = adapter.predict(None)
            self.assertFalse(out.available)
            self.assertIn("No backbone weights path configured", out.reason)
        finally:
            os.unlink(fc_path)

    def test_missing_backbone_weights_file(self):
        fc_path = _dummy_file(".pth")
        try:
            adapter = UniversalFakeDetectAdapter(
                enabled=True,
                backbone_weights_path="/nonexistent/ViT-L-14.pt",
                fc_weights_path=fc_path,
            )
            self.assertFalse(adapter.is_available())
            out = adapter.predict(None)
            self.assertFalse(out.available)
            self.assertIn("Backbone weights file not found", out.reason)
        finally:
            os.unlink(fc_path)

    def test_missing_fc_weights_path(self):
        backbone_path = _dummy_file(".pt")
        try:
            adapter = UniversalFakeDetectAdapter(
                enabled=True,
                backbone_weights_path=backbone_path,
                fc_weights_path="",
            )
            self.assertFalse(adapter.is_available())
            out = adapter.predict(None)
            self.assertFalse(out.available)
            self.assertIn("No FC head weights path configured", out.reason)
        finally:
            os.unlink(backbone_path)

    def test_missing_fc_weights_file(self):
        backbone_path = _dummy_file(".pt")
        try:
            adapter = UniversalFakeDetectAdapter(
                enabled=True,
                backbone_weights_path=backbone_path,
                fc_weights_path="/nonexistent/fc_weights.pth",
            )
            self.assertFalse(adapter.is_available())
            out = adapter.predict(None)
            self.assertFalse(out.available)
            self.assertIn("FC head weights file not found", out.reason)
        finally:
            os.unlink(backbone_path)

    @unittest.skipUnless(not _has_ml_deps(), "torch/clip are installed; this test is not applicable")
    def test_missing_dependencies(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        try:
            adapter = UniversalFakeDetectAdapter(
                enabled=True,
                backbone_weights_path=backbone_path,
                fc_weights_path=fc_path,
            )
            self.assertFalse(adapter.is_available())
            out = adapter.predict(None)
            self.assertFalse(out.available)
            self.assertIn("No module named", out.reason)
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path)

    def test_separate_backbone_and_fc_loading(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        backbone_state = {"visual.conv1.weight": object()}
        fc_state = {"fc.weight": object(), "fc.bias": object()}
        sentinel = object()
        calls: list[tuple[str, bool]] = []

        def fake_extract(path: str, *, allow_torchscript: bool = True):
            calls.append((path, allow_torchscript))
            return backbone_state if path == backbone_path else fc_state

        try:
            with mock.patch.object(ufd_module, "_extract_state_dict", side_effect=fake_extract), \
                 mock.patch.object(ufd_module, "_build_model", return_value=sentinel) as build:
                adapter = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path,
                    device="cpu",
                )
                self.assertTrue(adapter.is_available())
                self.assertEqual(
                    calls,
                    [(backbone_path, True), (fc_path, False)],
                )
                build.assert_called_once_with(backbone_state, fc_state, device="cpu")
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path)

    def test_lazy_load_and_cache_reuse_across_instances(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        sentinel = object()
        backbone_state = {"visual.conv1.weight": object()}
        fc_state = {"fc.weight": object(), "fc.bias": object()}
        try:
            with mock.patch.object(
                ufd_module,
                "_extract_state_dict",
                side_effect=[backbone_state, fc_state],
            ) as extract, mock.patch.object(ufd_module, "_build_model", return_value=sentinel) as build:
                adapter1 = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path,
                )
                self.assertTrue(adapter1.is_available())
                self.assertIs(adapter1._model, sentinel)

                adapter2 = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path,
                )
                self.assertTrue(adapter2.is_available())
                self.assertEqual(extract.call_count, 2)
                self.assertEqual(build.call_count, 1)
                self.assertIs(adapter2._model, sentinel)
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path)

    def test_cache_distinguishes_fc_head_path(self):
        backbone_path = _dummy_file(".pt")
        fc_path_a = _dummy_file(".pth")
        fc_path_b = _dummy_file(".pth")
        sentinel_a = object()
        sentinel_b = object()
        try:
            with mock.patch.object(
                ufd_module,
                "_extract_state_dict",
                return_value={"visual.conv1.weight": object()},
            ), mock.patch.object(
                ufd_module,
                "_build_model",
                side_effect=[sentinel_a, sentinel_b],
            ) as build:
                adapter_a = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path_a,
                )
                adapter_b = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path_b,
                )
                self.assertTrue(adapter_a.is_available())
                self.assertTrue(adapter_b.is_available())
                self.assertEqual(build.call_count, 2)
                self.assertIsNot(adapter_a._model, adapter_b._model)
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path_a)
            os.unlink(fc_path_b)

    def test_concurrent_first_time_load_runs_once(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        sentinel = object()
        worker_count = 4
        barrier = threading.Barrier(worker_count)
        load_calls = 0
        count_lock = threading.Lock()

        def fake_build(*args, **kwargs):
            nonlocal load_calls
            with count_lock:
                load_calls += 1
            threading.Event().wait(0.05)
            return sentinel

        def worker(_idx: int):
            adapter = UniversalFakeDetectAdapter(
                enabled=True,
                backbone_weights_path=backbone_path,
                fc_weights_path=fc_path,
            )
            barrier.wait(timeout=5)
            self.assertTrue(adapter.is_available())
            return adapter._model

        try:
            with mock.patch.object(
                ufd_module,
                "_extract_state_dict",
                return_value={"visual.conv1.weight": object()},
            ), mock.patch.object(ufd_module, "_build_model", side_effect=fake_build):
                with ThreadPoolExecutor(max_workers=worker_count) as pool:
                    results = list(pool.map(worker, range(worker_count)))
                self.assertEqual(load_calls, 1)
                self.assertTrue(all(model is sentinel for model in results))
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path)

    def test_failed_load_is_not_cached(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        sentinel = object()
        try:
            with mock.patch.object(
                ufd_module,
                "_extract_state_dict",
                return_value={"visual.conv1.weight": object()},
            ), mock.patch.object(
                ufd_module,
                "_build_model",
                side_effect=[ValueError("corrupt"), sentinel],
            ) as build:
                adapter1 = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path,
                )
                self.assertFalse(adapter1.is_available())
                self.assertIn("corrupt", adapter1._load_error or "")

                adapter2 = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path,
                )
                self.assertTrue(adapter2.is_available())
                self.assertIs(adapter2._model, sentinel)
                self.assertEqual(build.call_count, 2)
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path)

    def test_predict_does_not_double_load_on_failure(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        try:
            adapter = UniversalFakeDetectAdapter(
                enabled=True,
                backbone_weights_path=backbone_path,
                fc_weights_path=fc_path,
            )
            with mock.patch.object(
                ufd_module,
                "_load_model",
                side_effect=RuntimeError("boom"),
            ) as load_fn:
                out = adapter.predict(None)
                self.assertFalse(out.available)
                self.assertEqual(load_fn.call_count, 1)
                self.assertIn("boom", out.reason)
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path)

    def test_predict_with_unavailable_image_returns_unavailable(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        sentinel = object()
        try:
            with mock.patch.object(ufd_module, "_load_model", return_value=sentinel):
                adapter = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path,
                )
                self.assertTrue(adapter.is_available())
                out = adapter.predict(None)
                self.assertFalse(out.available)
                self.assertIsNone(out.score)
                self.assertEqual(out.confidence, 0.0)
                self.assertIn("Detector inference failed", out.reason)
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path)

    def test_predict_returns_uncalibrated_none_confidence(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        fake_model = mock.Mock()
        fake_model.predict.return_value = 0.82
        try:
            with mock.patch.object(ufd_module, "_load_model", return_value=fake_model), \
                 mock.patch.object(ufd_module, "_preprocess_image", return_value=object()):
                adapter = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path,
                    device="cpu",
                )
                out = adapter.predict(object())
                self.assertTrue(out.available)
                self.assertAlmostEqual(out.score, 0.82, places=6)
                self.assertIsNone(out.confidence)
                self.assertFalse(out.evidence.get("calibrated"))
                self.assertEqual(out.evidence.get("score_type"), "uncalibrated_sigmoid_probability")
                self.assertEqual(out.evidence.get("device"), "cpu")
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path)

    def test_predict_rejects_non_finite_probability(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        fake_model = mock.Mock()
        for bad_value in (float("nan"), float("inf"), float("-inf")):
            fake_model.predict.return_value = bad_value
            try:
                with mock.patch.object(ufd_module, "_load_model", return_value=fake_model), \
                     mock.patch.object(ufd_module, "_preprocess_image", return_value=object()):
                    adapter = UniversalFakeDetectAdapter(
                        enabled=True,
                        backbone_weights_path=backbone_path,
                        fc_weights_path=fc_path,
                    )
                    out = adapter.predict(object())
                    self.assertFalse(out.available)
                    self.assertIsNone(out.score)
                    self.assertEqual(out.confidence, 0.0)
                    self.assertIn("non-finite", out.detail)
            finally:
                pass
        os.unlink(backbone_path)
        os.unlink(fc_path)

    def test_device_validation_accepts_cpu_and_rejects_others(self):
        backbone_path = _dummy_file(".pt")
        fc_path = _dummy_file(".pth")
        sentinel = object()
        try:
            with mock.patch.object(ufd_module, "_load_model", return_value=sentinel) as load_fn:
                ok_adapter = UniversalFakeDetectAdapter(
                    enabled=True,
                    backbone_weights_path=backbone_path,
                    fc_weights_path=fc_path,
                    device=" CPU ",
                )
                self.assertTrue(ok_adapter.is_available())
                load_fn.assert_called_once_with(backbone_path, fc_path, device="cpu")

            for bad_device in ("cuda", "cuda:0", "mps", "", "invalid"):
                with mock.patch.object(ufd_module, "_load_model", return_value=sentinel) as load_fn:
                    bad_adapter = UniversalFakeDetectAdapter(
                        enabled=True,
                        backbone_weights_path=backbone_path,
                        fc_weights_path=fc_path,
                        device=bad_device,
                    )
                    self.assertFalse(bad_adapter.is_available())
                    out = bad_adapter.predict(None)
                    self.assertFalse(out.available)
                    self.assertIn("Unsupported device", out.reason)
                    load_fn.assert_not_called()
        finally:
            os.unlink(backbone_path)
            os.unlink(fc_path)

    def test_extract_state_dict_rejects_non_mapping_and_empty(self):
        path = _dummy_file(".pth")
        try:
            for bad_payload in ([1, 2, 3], "not-a-dict", {}):
                fake_torch = _fake_torch_module(load_return=bad_payload)
                with mock.patch.dict(sys.modules, {"torch": fake_torch}):
                    with self.assertRaises(ValueError):
                        ufd_module._extract_state_dict(path, allow_torchscript=False)
        finally:
            os.unlink(path)

    def test_fc_head_validation_rejects_unsupported_and_malformed(self):
        fake_torch = _fake_torch_module()
        with mock.patch.dict(sys.modules, {"torch": fake_torch}):
            # Bare weight/bias is intentionally unverified and must be rejected.
            with self.assertRaises(ValueError) as ctx:
                ufd_module._load_fc_head(
                    {"weight": _FakeTensor((1, 768)), "bias": _FakeTensor((1,))},
                    768,
                )
            self.assertIn("Unsupported UFD FC head checkpoint format", str(ctx.exception))

            # Ambiguous multiple key pairs rejected.
            with self.assertRaises(ValueError) as ctx:
                ufd_module._load_fc_head(
                    {
                        "head.weight": _FakeTensor((1, 768)),
                        "head.bias": _FakeTensor((1,)),
                        "fc.weight": _FakeTensor((1, 768)),
                        "fc.bias": _FakeTensor((1,)),
                    },
                    768,
                )
            self.assertIn("Ambiguous", str(ctx.exception))

            # Missing paired bias key rejected.
            with self.assertRaises(ValueError) as ctx:
                ufd_module._load_fc_head({"fc.weight": _FakeTensor((1, 768))}, 768)
            self.assertIn("fc.bias missing", str(ctx.exception))

            # Wrong shapes rejected.
            with self.assertRaises(ValueError):
                ufd_module._load_fc_head(
                    {"fc.weight": _FakeTensor((2, 768)), "fc.bias": _FakeTensor((1,))},
                    768,
                )
            with self.assertRaises(ValueError):
                ufd_module._load_fc_head(
                    {"fc.weight": _FakeTensor((1, 768)), "fc.bias": _FakeTensor((2,))},
                    768,
                )

            # Non-finite values rejected.
            with self.assertRaises(ValueError):
                ufd_module._load_fc_head(
                    {
                        "fc.weight": _FakeTensor((1, 768), finite=False),
                        "fc.bias": _FakeTensor((1,)),
                    },
                    768,
                )

            # Valid supported pair succeeds.
            head = ufd_module._load_fc_head(
                {"fc.weight": _FakeTensor((1, 768)), "fc.bias": _FakeTensor((1,))},
                768,
            )
            self.assertTrue(head.eval_called)

    def test_build_model_rejects_missing_visual_keys_and_does_not_mutate_input(self):
        fake_clip_model = types.SimpleNamespace(build_model=mock.Mock())
        fake_clip_pkg = types.SimpleNamespace(model=fake_clip_model)
        with mock.patch.dict(sys.modules, {"clip": fake_clip_pkg, "clip.model": fake_clip_model}):
            backbone = {"input_resolution": 224, "other.weight": object()}
            fc = {"fc.weight": object(), "fc.bias": object()}
            with self.assertRaises(ValueError) as ctx:
                ufd_module._build_model(backbone, fc, device="cpu")
            self.assertIn("missing visual encoder parameters", str(ctx.exception))
            self.assertIn("input_resolution", backbone)


class ScoringConfidenceTests(unittest.TestCase):
    def test_none_confidence_uses_neutral_weight(self):
        signals = [
            SignalResult(name="metadata_inconsistency", value=0.0, status="unavailable", reason="n/a"),
        ]
        # Two available detectors with confidence=None should be averaged equally (0.5).
        result = aggregate_results(
            signal_results=signals,
            detector_outputs=[
                DetectorOutput(name="d1", available=True, score=0.8, confidence=None),
                DetectorOutput(name="d2", available=True, score=0.2, confidence=None),
            ],
        )
        self.assertAlmostEqual(result.score, 0.5, places=6)

        # None (neutral weight 1.0) vs numeric confidence 1.0 should also average equally (0.5).
        result_mixed = aggregate_results(
            signal_results=signals,
            detector_outputs=[
                DetectorOutput(name="uncal", available=True, score=0.8, confidence=None),
                DetectorOutput(name="cal", available=True, score=0.2, confidence=1.0),
            ],
        )
        self.assertAlmostEqual(result_mixed.score, 0.5, places=6)

    def test_numeric_confidence_weighting_preserved(self):
        signals = [
            SignalResult(name="metadata_inconsistency", value=0.0, status="unavailable", reason="n/a"),
        ]
        result = aggregate_results(
            signal_results=signals,
            detector_outputs=[
                DetectorOutput(name="high", available=True, score=1.0, confidence=0.75),
                DetectorOutput(name="low", available=True, score=0.0, confidence=0.25),
            ],
        )
        self.assertAlmostEqual(result.score, 0.75, places=6)

    def test_unavailable_detector_does_not_contribute_fake_evidence(self):
        result = aggregate_results(
            signal_results=[
                SignalResult(name="metadata_inconsistency", value=0.0, status="unavailable", reason="n/a"),
            ],
            detector_outputs=[
                DetectorOutput(name="universal_fake_detect", available=False, score=None, confidence=0.0),
            ],
        )
        self.assertIn("insufficient_evidence", result.reasons)
        self.assertEqual(result.score, 0.5)


class ResizeSizeMathTests(unittest.TestCase):
    def test_compute_resize_size_preserves_aspect_ratio(self):
        self.assertEqual(_compute_resize_size(224, 224), (224, 224))
        self.assertEqual(_compute_resize_size(256, 256), (224, 224))
        self.assertEqual(_compute_resize_size(448, 224), (448, 224))
        self.assertEqual(_compute_resize_size(224, 448), (224, 448))
        self.assertEqual(_compute_resize_size(300, 200), (336, 224))
        self.assertEqual(_compute_resize_size(200, 300), (224, 336))
        self.assertEqual(_compute_resize_size(112, 224), (224, 448))
        self.assertEqual(_compute_resize_size(100, 400), (224, 896))
        self.assertEqual(_compute_resize_size(301, 200), (337, 224))


@unittest.skipUnless(_HAS_PIL, "Pillow is required for image geometry preprocessing tests")
class PillowPreprocessingTests(unittest.TestCase):
    def test_resize_uses_bicubic_and_center_crop_matches_official_transform(self):
        bicubic = Image.Resampling.BICUBIC if hasattr(Image, "Resampling") else Image.BICUBIC

        # 256x256 non-uniform image must be resized to 224x224, NOT cropped from original.
        img_sq = _gradient_image((256, 256))
        out_sq = _resize_and_center_crop(img_sq, 224)
        expected_sq = img_sq.resize((224, 224), bicubic)
        self.assertEqual(out_sq.size, (224, 224))
        self.assertEqual(out_sq.mode, "RGB")
        self.assertEqual(out_sq.tobytes(), expected_sq.tobytes())
        wrong_crop = img_sq.crop((16, 16, 240, 240))
        self.assertNotEqual(out_sq.tobytes(), wrong_crop.tobytes())

        # Mixed edges (100x400): scale short edge to 224 -> (224, 896), then center crop.
        img_mix = _gradient_image((100, 400))
        out_mix = _resize_and_center_crop(img_mix, 224)
        resized_mix = img_mix.resize((224, 896), bicubic)
        top = int(round((896 - 224) / 2.0))
        expected_mix = resized_mix.crop((0, top, 224, top + 224))
        self.assertEqual(out_mix.tobytes(), expected_mix.tobytes())

        # Odd difference (301x200 -> 337x224 -> left=round(113/2)=56).
        img_odd = _gradient_image((301, 200))
        out_odd = _resize_and_center_crop(img_odd, 224)
        resized_odd = img_odd.resize((337, 224), bicubic)
        left = int(round((337 - 224) / 2.0))
        expected_odd = resized_odd.crop((left, 0, left + 224, 224))
        self.assertEqual(out_odd.tobytes(), expected_odd.tobytes())

        # Small image (<224): upscale preserving aspect ratio, then center crop.
        img_small = _gradient_image((112, 224))
        out_small = _resize_and_center_crop(img_small, 224)
        resized_small = img_small.resize((224, 448), bicubic)
        expected_small = resized_small.crop((0, 112, 224, 336))
        self.assertEqual(out_small.tobytes(), expected_small.tobytes())

    def test_converts_non_rgb_modes(self):
        rgba = Image.new("RGBA", (300, 200), color=(10, 20, 30, 128))
        out_rgba = _resize_and_center_crop(rgba, 224)
        self.assertEqual(out_rgba.mode, "RGB")
        self.assertEqual(out_rgba.size, (224, 224))

        gray = Image.new("L", (200, 300), color=90)
        out_gray = _resize_and_center_crop(gray, 224)
        self.assertEqual(out_gray.mode, "RGB")
        self.assertEqual(out_gray.size, (224, 224))


@unittest.skipUnless(_preprocess_available(), "torch and Pillow are required for tensor preprocessing tests")
class PreprocessingTests(unittest.TestCase):
    def test_output_shape_and_dtype(self):
        from api.image_checker.models.universal_fake_detect import _preprocess_image

        img = _gray_image((300, 200))
        tensor = _preprocess_image(img)
        self.assertEqual(tuple(tensor.shape), (1, 3, 224, 224))
        self.assertEqual(tensor.dtype, torch.float32)

    def test_normalization_values(self):
        from api.image_checker.models.universal_fake_detect import _preprocess_image

        img = _gray_image((224, 224), color=(128, 128, 128))
        tensor = _preprocess_image(img)
        expected = (128 / 255.0 - CLIP_MEAN[0]) / CLIP_STD[0]
        self.assertAlmostEqual(float(tensor[0, 0, 0, 0]), expected, places=5)

    def test_center_crop_for_larger_image(self):
        from api.image_checker.models.universal_fake_detect import _preprocess_image

        bicubic = Image.Resampling.BICUBIC if hasattr(Image, "Resampling") else Image.BICUBIC
        img = _gradient_image((400, 256))
        tensor = _preprocess_image(img)
        resized = img.resize((350, 224), bicubic)
        left = int(round((350 - 224) / 2.0))
        expected_img = resized.crop((left, 0, left + 224, 224))
        expected_tensor = _preprocess_image(expected_img)
        self.assertTrue(torch.allclose(tensor, expected_tensor))


if __name__ == "__main__":
    unittest.main()
