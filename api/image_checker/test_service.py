"""Unit tests for the isolated image_checker module.

These tests use synthetic images and do not require external model weights.
Optional dependencies are handled via skip checks.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None  # type: ignore[assignment]

try:
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None  # type: ignore[assignment]

from api.image_checker.scoring import aggregate_results
from api.image_checker.schemas import SignalResult
from api.image_checker.service import ImageCheckError, check_image


def _png_bytes(color=(120, 120, 120), size=(64, 48)) -> bytes:
    if Image is None:
        raise RuntimeError("Pillow not available")
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _jpeg_bytes(color=(120, 120, 120), size=(64, 48), quality=90) -> bytes:
    if Image is None:
        raise RuntimeError("Pillow not available")
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


class ImageCheckerServiceTests(unittest.TestCase):
    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_check_image_png_returns_module_response_shape(self):
        result = check_image(_png_bytes(), filename="ok.png", content_type="image/png")
        self.assertIn("module_result", result)
        mr = result["module_result"]
        self.assertEqual(mr["module"], "detection.image")
        self.assertEqual(mr["version"], "0.1.0")
        self.assertIsInstance(mr["score"], float)
        self.assertIsInstance(mr["confidence"], float)
        self.assertIsInstance(mr["latency_ms"], int)
        self.assertGreaterEqual(mr["score"], 0.0)
        self.assertLessEqual(mr["score"], 1.0)
        self.assertGreaterEqual(mr["confidence"], 0.0)
        self.assertLessEqual(mr["confidence"], 1.0)
        self.assertIsInstance(mr["signals"], list)
        self.assertTrue(mr["signals"])
        self.assertTrue(all(set(s.keys()) == {"name", "value"} for s in mr["signals"]))
        self.assertTrue(all(isinstance(s["name"], str) and isinstance(s["value"], float) for s in mr["signals"]))

    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_check_image_jpeg_returns_expected_signals(self):
        result = check_image(_jpeg_bytes(), filename="ok.jpg", content_type="image/jpeg")
        names = [s["name"] for s in result["module_result"]["signals"]]
        self.assertEqual(
            names,
            ["metadata_inconsistency", "c2pa_provenance", "ela_anomaly", "fft_anomaly"],
        )

    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_invalid_bytes_rejected(self):
        with self.assertRaises(ImageCheckError):
            check_image(b"not-an-image", filename="bad.png", content_type="image/png")

    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_corrupted_png_rejected(self):
        data = _png_bytes()
        corrupted = data[: len(data) // 2]
        with self.assertRaises(ImageCheckError):
            check_image(corrupted, filename="broken.png", content_type="image/png")

    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_corrupted_jpeg_rejected(self):
        data = _jpeg_bytes()
        corrupted = data[: max(10, len(data) // 3)]
        with self.assertRaises(ImageCheckError):
            check_image(corrupted, filename="broken.jpg", content_type="image/jpeg")

    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_unsupported_format_rejected(self):
        gif_bytes = b"GIF89a" + b"0" * 64
        with self.assertRaises(ImageCheckError):
            check_image(gif_bytes, filename="anim.gif", content_type="image/gif")

    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_oversized_image_rejected(self):
        data = _png_bytes()
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump({"max_upload_bytes": 10, "allowed_mime_types": ["image/png", "image/jpeg", "image/webp"]}, f)
            cfg = f.name
        try:
            with self.assertRaises(ImageCheckError):
                check_image(data, filename="big.png", content_type="image/png", config_path=cfg)
        finally:
            os.unlink(cfg)

    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_content_type_mismatch_rejected(self):
        data = _png_bytes()
        with self.assertRaises(ImageCheckError):
            check_image(data, filename="x.jpg", content_type="image/jpeg")

    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_missing_c2pa_support_does_not_break_pipeline(self):
        result = check_image(_png_bytes(), filename="ok.png", content_type="image/png")
        c2pa = [s for s in result["signals_detailed"] if s["name"] == "c2pa_provenance"][0]
        # In this temp env c2pa-python is not installed, so this should be unavailable but safe.
        self.assertIn(c2pa["status"], {"unavailable", "ok"})
        if c2pa["status"] == "unavailable":
            self.assertEqual(c2pa["value"], 0.0)

    @unittest.skipUnless(Image is not None, "Pillow is required for image I/O tests")
    def test_unavailable_detector_signals_do_not_make_fake(self):
        # Disable every model so this test does not depend on local weights.
        from api.image_checker.service import CONFIG_PATH

        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        for model_cfg in config.get("models", {}).values():
            model_cfg["enabled"] = False
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(config, f)
            cfg = f.name
        try:
            result = check_image(
                _png_bytes(), filename="clean.png", content_type="image/png", config_path=cfg
            )
        finally:
            os.unlink(cfg)
        mr = result["module_result"]
        # No models enabled; forensic/metadata checks on clean synthetic image should not produce high fake score.
        self.assertLess(mr["score"], 0.7)
        self.assertIn("detectors", result)
        self.assertTrue(all(d["available"] is False for d in result["detectors"]))


class ScoringTests(unittest.TestCase):
    def test_unavailable_signals_do_not_create_fake_evidence(self):
        result = aggregate_results(
            signal_results=[
                SignalResult(name="metadata_inconsistency", value=0.0, status="unavailable", reason="x"),
                SignalResult(name="c2pa_provenance", value=0.0, status="unavailable", reason="x"),
                SignalResult(name="ela_anomaly", value=0.0, status="unavailable", reason="x"),
                SignalResult(name="fft_anomaly", value=0.0, status="unavailable", reason="x"),
            ],
            detector_outputs=[],
        )
        self.assertIn("insufficient_evidence", result.reasons)
        self.assertLessEqual(result.confidence, 0.2)
        self.assertEqual(result.score, 0.5)

    def test_forensics_only_flagged_signal_is_capped_and_not_definitive(self):
        result = aggregate_results(
            signal_results=[
                SignalResult(name="metadata_inconsistency", value=0.0, status="ok", reason="ok"),
                SignalResult(name="c2pa_provenance", value=0.0, status="ok", reason="ok"),
                SignalResult(name="ela_anomaly", value=0.9, status="flagged", reason="ela", severity="warning"),
                SignalResult(name="fft_anomaly", value=0.0, status="ok", reason="ok"),
            ],
            detector_outputs=[],
        )
        self.assertIn("ela_anomaly", result.reasons)
        self.assertLess(result.score, 0.8)
        self.assertLess(result.confidence, 0.8)


if __name__ == "__main__":
    unittest.main()
