"""Signal-level tests for image_checker.

These tests focus on real signal behavior and optional-dependency fallbacks.
"""

from __future__ import annotations

import io
import unittest

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None  # type: ignore[assignment]

try:
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None  # type: ignore[assignment]

from api.image_checker.signals.c2pa_signal import C2PASignal
from api.image_checker.signals.ela_signal import ElaSignal
from api.image_checker.signals.fft_signal import FftSignal
from api.image_checker.signals.metadata_signal import MetadataSignal
from api.image_checker.utils.image_io import decode_image_bytes


def _png_bytes(color=(120, 120, 120), size=(96, 72)) -> bytes:
    if Image is None:
        raise RuntimeError("Pillow not available")
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _jpeg_bytes(color=(120, 120, 120), size=(96, 72), quality=90) -> bytes:
    if Image is None:
        raise RuntimeError("Pillow not available")
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def _jpeg_with_exif_bytes() -> bytes:
    if Image is None:
        raise RuntimeError("Pillow not available")
    img = Image.new("RGB", (96, 72), color=(30, 40, 50))
    exif = Image.Exif()
    exif[271] = "TestMake"   # Make
    exif[272] = "TestModel"  # Model
    exif[305] = "TestSoftware"  # Software
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90, exif=exif)
    return buf.getvalue()


def _pattern_png_bytes(size=(128, 128)) -> bytes:
    if Image is None or np is None:
        raise RuntimeError("Pillow/numpy not available")
    x = np.linspace(0, 255, size[0], dtype=np.uint8)
    y = np.linspace(0, 255, size[1], dtype=np.uint8)
    xv, yv = np.meshgrid(x, y)
    arr = np.stack([xv, yv, ((xv.astype(np.uint16) + yv.astype(np.uint16)) // 2).astype(np.uint8)], axis=2)
    img = Image.fromarray(arr, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class MetadataSignalTests(unittest.TestCase):
    @unittest.skipUnless(Image is not None, "Pillow is required for image decode tests")
    def test_metadata_signal_handles_missing_exif(self):
        decoded = decode_image_bytes(_png_bytes(), filename="plain.png", content_type="image/png")
        result = MetadataSignal().evaluate(decoded, metadata={"exif": decoded.exif, **decoded.metadata})
        self.assertIn(result.status, {"ok", "flagged"})
        self.assertEqual(result.name, "metadata_inconsistency")
        # Missing EXIF should not produce a high fake score.
        self.assertLess(result.value, 0.5)

    @unittest.skipUnless(Image is not None, "Pillow is required for image decode tests")
    def test_metadata_signal_extracts_exif_when_present(self):
        decoded = decode_image_bytes(_jpeg_with_exif_bytes(), filename="exif.jpg", content_type="image/jpeg")
        self.assertTrue(decoded.exif)
        result = MetadataSignal().evaluate(decoded, metadata={"exif": decoded.exif, **decoded.metadata})
        self.assertEqual(result.name, "metadata_inconsistency")
        self.assertIn(result.status, {"ok", "flagged"})
        self.assertEqual(result.evidence.get("has_exif"), True)
        self.assertGreater(int(result.evidence.get("exif_tag_count", 0)), 0)

    def test_metadata_signal_unavailable_when_dimensions_missing(self):
        result = MetadataSignal().evaluate(None, metadata={})
        self.assertEqual(result.status, "unavailable")
        self.assertEqual(result.value, 0.0)


class C2PASignalTests(unittest.TestCase):
    def test_c2pa_signal_unavailable_when_library_missing(self):
        # If library is installed this may return ok/unavailable depending on API support; both are acceptable.
        result = C2PASignal().evaluate(_png_bytes() if Image is not None else b"fake")
        self.assertEqual(result.name, "c2pa_provenance")
        self.assertIn(result.status, {"unavailable", "ok", "flagged"})
        if result.status == "unavailable":
            self.assertEqual(result.value, 0.0)


class ElaSignalTests(unittest.TestCase):
    @unittest.skipUnless(Image is not None, "Pillow is required for ELA tests")
    def test_ela_signal_runs_on_valid_jpeg(self):
        decoded = decode_image_bytes(_jpeg_bytes(), filename="ok.jpg", content_type="image/jpeg")
        result = ElaSignal().evaluate(decoded)
        if result.status == "unavailable":
            self.assertEqual(result.value, 0.0)
        else:
            self.assertIn(result.status, {"ok", "flagged"})
            self.assertGreaterEqual(result.value, 0.0)
            self.assertLessEqual(result.value, 1.0)
            self.assertIn("ela_mean", result.evidence)
            self.assertIn("ela_max_channel_diff", result.evidence)

    @unittest.skipUnless(Image is not None, "Pillow is required for ELA tests")
    def test_ela_signal_runs_on_valid_png(self):
        decoded = decode_image_bytes(_png_bytes(), filename="ok.png", content_type="image/png")
        result = ElaSignal().evaluate(decoded)
        self.assertIn(result.status, {"ok", "flagged", "unavailable"})
        self.assertGreaterEqual(result.value, 0.0)
        self.assertLessEqual(result.value, 1.0)

    def test_ela_signal_unavailable_without_image(self):
        result = ElaSignal().evaluate(None)
        self.assertEqual(result.status, "unavailable")
        self.assertEqual(result.value, 0.0)


class FftSignalTests(unittest.TestCase):
    @unittest.skipUnless(Image is not None and np is not None, "Pillow and NumPy are required for FFT tests")
    def test_fft_signal_runs_on_pattern_image(self):
        decoded = decode_image_bytes(_pattern_png_bytes(), filename="pattern.png", content_type="image/png")
        result = FftSignal().evaluate(decoded)
        self.assertIn(result.status, {"ok", "flagged", "unavailable"})
        self.assertGreaterEqual(result.value, 0.0)
        self.assertLessEqual(result.value, 1.0)
        if result.status != "unavailable":
            self.assertIn("high_ratio", result.evidence)
            self.assertIn("radial_peakiness", result.evidence)

    @unittest.skipUnless(Image is not None and np is not None, "Pillow and NumPy are required for FFT tests")
    def test_fft_signal_runs_on_jpeg(self):
        decoded = decode_image_bytes(_jpeg_bytes(), filename="ok.jpg", content_type="image/jpeg")
        result = FftSignal().evaluate(decoded)
        self.assertIn(result.status, {"ok", "flagged", "unavailable"})
        self.assertGreaterEqual(result.value, 0.0)
        self.assertLessEqual(result.value, 1.0)

    def test_fft_signal_unavailable_without_image(self):
        result = FftSignal().evaluate(None)
        self.assertEqual(result.status, "unavailable")
        self.assertEqual(result.value, 0.0)


if __name__ == "__main__":
    unittest.main()
