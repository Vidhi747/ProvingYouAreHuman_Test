"""Unit tests for Stage 7.1 image-checker endpoint helpers.

These tests do not require FastAPI multipart uploads, Pillow, PyTorch,
local ML weights, or external downloads.
"""

from __future__ import annotations

import asyncio
import unittest

from api.image_checker.endpoint import (
    apply_review_safeguard,
    build_image_response,
    map_image_error,
    merge_reasons,
    read_upload_bounded,
)
from api.image_checker.schemas import ImageCheckError


class _FakeUpload:
    """In-memory async upload double that records read sizes and closure."""

    def __init__(self, data: bytes, *, fail_after_reads: int | None = None, close_raises: bool = False):
        self._data = data
        self._offset = 0
        self._fail_after_reads = fail_after_reads
        self._close_raises = close_raises
        self.read_sizes: list[int] = []
        self.total_bytes_read = 0
        self.closed = False

    async def read(self, size: int = -1) -> bytes:
        self.read_sizes.append(size)
        if self._fail_after_reads is not None and len(self.read_sizes) > self._fail_after_reads:
            raise RuntimeError("simulated read failure")
        if self._offset >= len(self._data):
            return b""
        if size is None or size < 0:
            chunk = self._data[self._offset :]
        else:
            chunk = self._data[self._offset : self._offset + size]
        self._offset += len(chunk)
        self.total_bytes_read += len(chunk)
        return chunk

    async def close(self) -> None:
        self.closed = True
        if self._close_raises:
            raise RuntimeError("simulated close failure")


class _SyncUpload:
    """Sync upload double to ensure both sync and async stream interfaces work."""

    def __init__(self, data: bytes):
        self._data = data
        self._offset = 0
        self.closed = False

    def read(self, size: int = -1) -> bytes:
        chunk = self._data[self._offset : self._offset + size]
        self._offset += len(chunk)
        return chunk

    def close(self) -> None:
        self.closed = True


def _sample_service_result(*, detectors=None, signals_detailed=None, image=None, reasons=None, summary=None):
    return {
        "module_result": {
            "module": "detection.image",
            "score": 0.42,
            "confidence": 0.30,
            "signals": [{"name": "ela_anomaly", "value": 0.6}],
            "latency_ms": 17,
            "version": "0.1.0",
        },
        "reasons": reasons if reasons is not None else ["ela_anomaly", "insufficient_evidence"],
        "summary": summary if summary is not None else "Image analysis completed using available signals.",
        "signals_detailed": signals_detailed
        if signals_detailed is not None
        else [
            {
                "name": "metadata_inconsistency",
                "value": 0.1,
                "status": "ok",
                "reason": "Metadata checked for /tmp/uploads/secret.jpg",
                "detail": "Internal path C:\\Users\\alice\\photo.jpg",
                "severity": "info",
                "evidence": {
                    "exif": {"GPSLatitude": [37, 46, 0], "Artist": "Alice"},
                    "filename": "secret_passport.jpg",
                    "raw_bytes": b"\x89PNG\r\n\x1a\n",
                },
            },
            {
                "name": "c2pa_provenance",
                "value": 0.0,
                "status": "unavailable",
                "reason": "C2PA library is not installed.",
                "detail": "skip",
                "severity": "info",
                "evidence": {"library_available": False},
            },
        ],
        "detectors": detectors
        if detectors is not None
        else [
            {
                "name": "universal_fake_detect",
                "available": False,
                "score": None,
                "confidence": 0.0,
                "reason": "UniversalFakeDetect is disabled by configuration.",
                "detail": "local path C:\\models\\ViT-L-14.pt",
                "evidence": {},
            }
        ],
        "image": image
        if image is not None
        else {
            "format": "PNG",
            "mime_type": "image/png",
            "width": 640,
            "height": 480,
            "size_bytes": 12345,
            "filename": "secret_passport.png",
            "exif": {"GPSLongitude": [-122, 25, 0]},
            "raw_bytes": b"RAWBYTES",
            "base64": "aGVsbG8=",
            "path": "C:\\temp\\upload_1.png",
        },
    }


class ReadUploadBoundedTests(unittest.TestCase):
    def test_reads_valid_upload_in_chunks_and_closes(self):
        payload = b"A" * 100
        upload = _FakeUpload(payload)
        result = asyncio.run(read_upload_bounded(upload, max_bytes=120, chunk_size=32))
        self.assertEqual(result, payload)
        self.assertTrue(upload.closed)
        self.assertTrue(all(size <= 32 for size in upload.read_sizes))

    def test_accepts_upload_at_exact_limit(self):
        payload = b"B" * 64
        upload = _FakeUpload(payload)
        result = asyncio.run(read_upload_bounded(upload, max_bytes=64, chunk_size=16))
        self.assertEqual(result, payload)
        self.assertTrue(upload.closed)

    def test_rejects_oversized_upload_at_limit_plus_one_and_closes(self):
        payload = b"C" * 500
        upload = _FakeUpload(payload)
        with self.assertRaises(ImageCheckError) as ctx:
            asyncio.run(read_upload_bounded(upload, max_bytes=100, chunk_size=30))
        self.assertIn("exceeds maximum allowed size", str(ctx.exception))
        self.assertTrue(upload.closed)
        self.assertEqual(upload.total_bytes_read, 101)

    def test_rejects_empty_upload_and_closes(self):
        upload = _FakeUpload(b"")
        with self.assertRaises(ImageCheckError) as ctx:
            asyncio.run(read_upload_bounded(upload, max_bytes=100))
        self.assertIn("empty", str(ctx.exception))
        self.assertTrue(upload.closed)

    def test_closes_upload_on_stream_failure_without_masking_error(self):
        upload = _FakeUpload(b"D" * 100, fail_after_reads=1, close_raises=True)
        with self.assertRaises(RuntimeError) as ctx:
            asyncio.run(read_upload_bounded(upload, max_bytes=100, chunk_size=16))
        self.assertIn("simulated read failure", str(ctx.exception))
        self.assertTrue(upload.closed)

    def test_rejects_invalid_upload_object_and_sync_upload(self):
        with self.assertRaises(ImageCheckError):
            asyncio.run(read_upload_bounded(object(), max_bytes=100))

        sync_upload = _SyncUpload(b"hello")
        result = asyncio.run(read_upload_bounded(sync_upload, max_bytes=100, chunk_size=3))
        self.assertEqual(result, b"hello")
        self.assertTrue(sync_upload.closed)


class MapImageErrorTests(unittest.TestCase):
    def test_maps_oversized_to_413_sanitized(self):
        status, msg = map_image_error(
            ImageCheckError("Image exceeds maximum allowed size of 10485760 bytes.")
        )
        self.assertEqual(status, 413)
        self.assertNotIn("10485760", msg)

    def test_maps_missing_pillow_to_503(self):
        status, msg = map_image_error(
            ImageCheckError(
                "Image decoding dependency is unavailable (Pillow). Install Pillow to enable image analysis."
            )
        )
        self.assertEqual(status, 503)
        self.assertIn("unavailable", msg.lower())

    def test_maps_empty_corrupt_unsupported_mismatch_to_422(self):
        cases = [
            "Uploaded image is empty.",
            "Unsupported image format: image/gif",
            "Declared content type 'image/jpeg' does not match detected image type 'image/png'.",
            "Image is corrupted or could not be decoded safely.",
            "Image dimensions are too large (99999x99999=9999800001 pixels).",
            "Uploaded file is not a valid supported image.",
        ]
        for text in cases:
            status, msg = map_image_error(ImageCheckError(text))
            self.assertEqual(status, 422, msg=text)
            self.assertNotIn("99999", msg)

    def test_sanitizes_unknown_error_and_paths(self):
        status, msg = map_image_error(
            ImageCheckError("Unexpected failure reading C:\\Users\\bob\\secret.png")
        )
        self.assertEqual(status, 422)
        self.assertNotIn("Users", msg)
        self.assertNotIn("secret.png", msg)

        status_500, msg_500 = map_image_error(RuntimeError("Traceback /etc/passwd boom"))
        self.assertEqual(status_500, 500)
        self.assertNotIn("/etc/passwd", msg_500)
        self.assertNotIn("Traceback", msg_500)


class MergeReasonsAndSafeguardTests(unittest.TestCase):
    def test_merge_reasons_deduplicates_preserving_order(self):
        merged = merge_reasons(
            ["ela_anomaly", "fft_anomaly"],
            ["fft_anomaly", "insufficient_evidence", "", None],
            ["ela_anomaly", "no_ai_detector_available"],
        )
        self.assertEqual(
            merged,
            ["ela_anomaly", "fft_anomaly", "insufficient_evidence", "no_ai_detector_available"],
        )

    def test_review_safeguard_blocks_unbacked_verify(self):
        # Neither AI model available nor verified C2PA (present_unverified is NOT verified).
        status, extra = apply_review_safeguard(
            status="VERIFY",
            detectors=[{"name": "universal_fake_detect", "available": False, "score": None}],
            signals_detailed=[
                {
                    "name": "c2pa_provenance",
                    "status": "ok",
                    "evidence": {"validation_state": "present_unverified"},
                }
            ],
        )
        self.assertEqual(status, "REVIEW")
        self.assertEqual(extra, ["no_ai_detector_available"])

    def test_review_safeguard_allows_verify_with_available_model_or_verified_c2pa(self):
        status_model, extra_model = apply_review_safeguard(
            status="VERIFY",
            detectors=[{"name": "universal_fake_detect", "available": True, "score": 0.1}],
        )
        self.assertEqual(status_model, "VERIFY")
        self.assertEqual(extra_model, [])

        status_c2pa, extra_c2pa = apply_review_safeguard(
            status="VERIFY",
            detectors=[{"name": "universal_fake_detect", "available": False, "score": None}],
            signals_detailed=[
                {
                    "name": "c2pa_provenance",
                    "status": "ok",
                    "evidence": {"validation_state": "verified"},
                }
            ],
        )
        self.assertEqual(status_c2pa, "VERIFY")
        self.assertEqual(extra_c2pa, [])

    def test_review_safeguard_leaves_review_and_reject_unchanged(self):
        self.assertEqual(apply_review_safeguard(status="REJECT"), ("REJECT", []))
        self.assertEqual(apply_review_safeguard(status="REVIEW"), ("REVIEW", []))


class BuildImageResponseTests(unittest.TestCase):
    def test_builds_flat_safe_response_compatible_with_check_message(self):
        service_result = _sample_service_result()
        signed = {"verdictId": "vrd-123", "token": "tok"}
        response = build_image_response(
            check_id="img-12345678",
            status="review",
            service_result=service_result,
            fused_reasons=["ela_anomaly", "custom_fused"],
            checked_at="2026-12-27T00:00:00+00:00",
            signed_verdict=signed,
        )

        # Flat fields compatible with /check/message.
        self.assertEqual(response["checkId"], "img-12345678")
        self.assertEqual(response["status"], "REVIEW")
        self.assertEqual(response["riskLevel"], "MEDIUM")
        self.assertEqual(response["module"], "detection.image")
        self.assertEqual(response["score"], 0.42)
        self.assertEqual(response["confidence"], 0.30)
        self.assertEqual(response["latency_ms"], 17)
        self.assertEqual(response["version"], "0.1.0")
        self.assertEqual(response["signedVerdict"], signed)
        self.assertFalse(response["demoMode"])
        self.assertFalse(response["aiModelAvailable"])
        self.assertEqual(
            response["reasons"],
            ["ela_anomaly", "custom_fused", "insufficient_evidence"],
        )

        # Only safe image summary keys survive.
        self.assertEqual(
            set(response["image"].keys()),
            {"format", "mime_type", "width", "height", "size_bytes"},
        )

        # Signal/detector objects must omit raw `evidence` and internal `detail` keys.
        for sig in response["signals"]:
            self.assertNotIn("evidence", sig)
            self.assertNotIn("detail", sig)
        for det in response["detectors"]:
            self.assertNotIn("evidence", det)
            self.assertNotIn("detail", det)

        # Sensitive data strictly excluded anywhere in serialized output.
        serialized = repr(response)
        for forbidden in (
            "secret_passport",
            "GPSLatitude",
            "GPSLongitude",
            "Alice",
            "RAWBYTES",
            "aGVsbG8=",
            "C:\\Users",
            "C:\\models",
            "C:\\temp",
            "/tmp/uploads",
            "Internal path",
        ):
            self.assertNotIn(forbidden, serialized)

    def test_does_not_fabricate_ai_model_availability_and_does_not_silently_override_status(self):
        service_result = _sample_service_result()
        response = build_image_response(
            check_id="img-0001",
            status="VERIFY",
            service_result=service_result,
            checked_at="2026-12-27T00:00:00+00:00",
        )
        # build_image_response preserves caller-supplied status rather than silently overriding fusion.
        self.assertEqual(response["status"], "VERIFY")
        self.assertFalse(response["aiModelAvailable"])
        self.assertIn("no AI detector active", response["headline"])
        self.assertEqual(response["detectors"][0]["available"], False)
        self.assertIsNone(response["detectors"][0]["score"])

    def test_preserves_uncalibrated_none_confidence_on_available_detector(self):
        service_result = _sample_service_result(
            detectors=[
                {
                    "name": "universal_fake_detect",
                    "available": True,
                    "score": 0.77,
                    "confidence": None,
                    "reason": "ok",
                    "detail": "internal",
                    "evidence": {"calibrated": False, "score_type": "uncalibrated_sigmoid_probability"},
                }
            ]
        )
        response = build_image_response(
            check_id="img-0002",
            status="REJECT",
            service_result=service_result,
            checked_at="2026-12-27T00:00:00+00:00",
        )
        self.assertTrue(response["aiModelAvailable"])
        det = response["detectors"][0]
        self.assertEqual(det["score"], 0.77)
        self.assertIsNone(det["confidence"])
        self.assertIs(det["calibrated"], False)


if __name__ == "__main__":
    unittest.main()
