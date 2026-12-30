"""Stage 7.3 FastAPI integration tests for POST /check/image.

Uses a temporary SQLite database so api/audit.db is never modified.
UniversalFakeDetect runs when its weights are present; otherwise the detector
reports unavailable and does not count as fake evidence.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import gc
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

import api.db as db_module
from api.image_checker.schemas import ImageCheckError
from api.signing import verify_verdict


def _png_bytes(size=(64, 48), color=(120, 120, 120)) -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _jpeg_with_exif_bytes(size=(64, 48), color=(120, 120, 120)) -> bytes:
    img = Image.new("RGB", size, color=color)
    exif = img.getexif()
    exif[0x013B] = "AliceSecretArtist"
    exif[0x010F] = "SecretCameraMake"
    exif[0x010E] = "GPSLatitude secret coordinate"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90, exif=exif)
    return buf.getvalue()


class _TrackedUpload:
    """Async UploadFile test double verifying close() on all execution paths."""

    def __init__(self, data: bytes, content_type: str = "image/png", filename: str = "tracked.png"):
        self._data = data
        self._offset = 0
        self.content_type = content_type
        self.filename = filename
        self.close_count = 0

    async def read(self, size: int = -1) -> bytes:
        if self._offset >= len(self._data):
            return b""
        if size is None or size < 0:
            chunk = self._data[self._offset :]
        else:
            chunk = self._data[self._offset : self._offset + size]
        self._offset += len(chunk)
        return chunk

    async def close(self) -> None:
        self.close_count += 1


class ImageEndpointIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp_dir = tempfile.TemporaryDirectory()
        cls._orig_db_path = db_module.DB_PATH
        cls._test_db_path = Path(cls._tmp_dir.name) / "test_audit.db"
        db_module.DB_PATH = cls._test_db_path

        import api.main as main_module

        cls.main = main_module
        cls.main.init_db()
        cls.client = TestClient(cls.main.app)

    @classmethod
    def tearDownClass(cls) -> None:
        db_module.DB_PATH = cls._orig_db_path
        # api/db.py uses `with sqlite3.connect(...)` which commits without closing;
        # force GC so Windows releases file handles before removing the temp dir.
        gc.collect()
        cls._tmp_dir.cleanup()

    def setUp(self) -> None:
        self.main.RECENT_LOGS.clear()
        with contextlib.closing(sqlite3.connect(self._test_db_path)) as conn:
            with conn:
                conn.execute("DELETE FROM verdicts")
                conn.execute("DELETE FROM module_results")
                conn.execute("DELETE FROM consents")
                conn.execute("DELETE FROM challenges")
                conn.execute("DELETE FROM sessions")

    def test_valid_png_upload_returns_signed_verdict_and_verdict_list_label(self):
        data = _png_bytes()
        resp = self.client.post(
            "/check/image",
            files={"file": ("secret_upload.png", data, "image/png")},
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()

        self.assertTrue(body["checkId"].startswith("img-"))
        self.assertEqual(body["module"], "detection.image")
        self.assertFalse(body["demoMode"])
        self.assertEqual(
            set(body["image"].keys()),
            {"format", "mime_type", "width", "height", "size_bytes"},
        )
        self.assertEqual(body["image"]["format"], "PNG")
        self.assertEqual(body["image"]["mime_type"], "image/png")

        # Verify the detector reports its real state and a usable score.
        ufd = [d for d in body["detectors"] if d["name"] == "universal_fake_detect"][0]
        self.assertEqual(ufd["available"], body["aiModelAvailable"])
        if ufd["available"]:
            self.assertIsNotNone(ufd["score"])
            self.assertGreaterEqual(ufd["score"], 0.0)
            self.assertLessEqual(ufd["score"], 1.0)
            self.assertFalse(ufd["calibrated"])
        else:
            self.assertIsNone(ufd["score"])

        # Verify Ed25519 signature & method="image_check".
        token = body["signedVerdict"]["token"]
        verified = verify_verdict(token)
        self.assertTrue(verified["valid"])
        self.assertEqual(verified["payload"]["method"], "image_check")
        self.assertEqual(verified["payload"]["status"], body["status"])

        # Without any AI detector the review safeguard must force REVIEW.
        if not body["aiModelAvailable"]:
            self.assertEqual(body["status"], "REVIEW")
            self.assertIn("no_ai_detector_available", body["reasons"])
            self.assertIn("no_ai_detector_available", verified["payload"]["reasons"])

        # GET /verdict must label channel="image" as method="image_check".
        verdict_list = self.client.get("/verdict")
        self.assertEqual(verdict_list.status_code, 200)
        sessions = verdict_list.json()["sessions"]
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["method"], "image_check")
        self.assertEqual(sessions[0]["channelLabel"], "Image")

    def test_valid_jpeg_upload_and_privacy_in_response_db_and_logs(self):
        data = _jpeg_with_exif_bytes()
        b64_prefix = base64.b64encode(data[:24]).decode("ascii")
        resp = self.client.post(
            "/check/image",
            files={"file": ("secret_exif_passport.jpg", data, "image/jpeg")},
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["image"]["format"], "JPEG")
        self.assertEqual(body["image"]["mime_type"], "image/jpeg")

        # Inspect HTTP response, RECENT_LOGS, and SQLite DB for sensitive leaks.
        combined_text = repr(body) + repr(self.main.RECENT_LOGS)
        with contextlib.closing(sqlite3.connect(self._test_db_path)) as conn:
            for table in ("sessions", "module_results", "verdicts"):
                rows = conn.execute(f"SELECT * FROM {table}").fetchall()
                combined_text += repr(rows)

        for forbidden in (
            "secret_exif_passport",
            "AliceSecretArtist",
            "SecretCameraMake",
            "GPSLatitude",
            b64_prefix,
            "\\xff\\xd8\\xff",
        ):
            self.assertNotIn(forbidden, combined_text)

        # Verify session channel persisted accurately.
        with contextlib.closing(sqlite3.connect(self._test_db_path)) as conn:
            channel = conn.execute("SELECT channel FROM sessions").fetchone()[0]
        self.assertEqual(channel, "image")

    def test_review_safeguard_forces_review_before_signing_on_low_score_heuristic(self):
        fake_result = {
            "module_result": {
                "module": "detection.image",
                "score": 0.05,
                "confidence": 0.50,
                "signals": [{"name": "metadata_inconsistency", "value": 0.0}],
                "latency_ms": 5,
                "version": "0.1.0",
            },
            "reasons": ["no_strong_manipulation_signals"],
            "summary": "Heuristic-only check.",
            "signals_detailed": [
                {
                    "name": "c2pa_provenance",
                    "value": 0.0,
                    "status": "ok",
                    "reason": "C2PA manifest present.",
                    "detail": "unverified",
                    "severity": "info",
                    "evidence": {"validation_state": "present_unverified"},
                }
            ],
            "detectors": [
                {
                    "name": "universal_fake_detect",
                    "available": False,
                    "score": None,
                    "confidence": 0.0,
                    "reason": "disabled",
                    "detail": "disabled",
                    "evidence": {},
                }
            ],
            "image": {
                "format": "PNG",
                "mime_type": "image/png",
                "width": 64,
                "height": 48,
                "size_bytes": 100,
            },
        }
        with mock.patch.object(self.main.image_checker, "check_image", return_value=fake_result):
            resp = self.client.post(
                "/check/image",
                files={"file": ("clean.png", _png_bytes(), "image/png")},
            )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "REVIEW")
        self.assertIn("no_ai_detector_available", body["reasons"])

        verified = verify_verdict(body["signedVerdict"]["token"])
        self.assertTrue(verified["valid"])
        self.assertEqual(verified["payload"]["status"], "REVIEW")
        self.assertIn("no_ai_detector_available", verified["payload"]["reasons"])

    def test_oversized_upload_returns_413(self):
        small_limit = 64
        with mock.patch.object(self.main, "DEFAULT_MAX_UPLOAD_BYTES", small_limit):
            resp = self.client.post(
                "/check/image",
                files={"file": ("big.png", b"X" * (small_limit + 10), "image/png")},
            )
        self.assertEqual(resp.status_code, 413)
        self.assertIn("maximum allowed size", resp.json()["detail"].lower())

    def test_invalid_uploads_return_422(self):
        cases = [
            ("empty.png", b"", "image/png"),
            ("anim.gif", b"GIF89a" + b"0" * 32, "image/gif"),
            ("mismatch.jpg", _png_bytes(), "image/jpeg"),
            ("corrupt.png", _png_bytes()[:20], "image/png"),
        ]
        for fname, content, ctype in cases:
            resp = self.client.post(
                "/check/image",
                files={"file": (fname, content, ctype)},
            )
            self.assertEqual(resp.status_code, 422, msg=f"{fname}: {resp.text}")

    def test_missing_pillow_returns_503_and_unexpected_error_returns_500(self):
        with mock.patch.object(
            self.main.image_checker,
            "check_image",
            side_effect=ImageCheckError("Image decoding dependency is unavailable (Pillow)."),
        ):
            resp_503 = self.client.post(
                "/check/image",
                files={"file": ("ok.png", _png_bytes(), "image/png")},
            )
        self.assertEqual(resp_503.status_code, 503)

        with mock.patch.object(
            self.main.image_checker,
            "check_image",
            side_effect=RuntimeError("Secret /internal/path traceback"),
        ):
            resp_500 = self.client.post(
                "/check/image",
                files={"file": ("ok.png", _png_bytes(), "image/png")},
            )
        self.assertEqual(resp_500.status_code, 500)
        self.assertNotIn("/internal/path", resp_500.json()["detail"])
        self.assertNotIn("Traceback", resp_500.json()["detail"])

    def test_upload_closed_on_success_and_failure(self):
        ok_upload = _TrackedUpload(_png_bytes())
        result = asyncio.run(self.main.check_image_endpoint(file=ok_upload))
        self.assertEqual(result["module"], "detection.image")
        self.assertGreaterEqual(ok_upload.close_count, 1)

        bad_upload = _TrackedUpload(_png_bytes())
        with mock.patch.object(
            self.main.image_checker,
            "check_image",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(self.main.check_image_endpoint(file=bad_upload))
        self.assertEqual(ctx.exception.status_code, 500)
        self.assertGreaterEqual(bad_upload.close_count, 1)

    def test_check_message_regression(self):
        resp = self.client.post(
            "/check/message",
            json={"text": "Hello, checking in about tomorrow's meeting."},
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["checkId"].startswith("msg-"))
        self.assertFalse(body["demoMode"])
        verified = verify_verdict(body["signedVerdict"]["token"])
        self.assertTrue(verified["valid"])
        self.assertEqual(verified["payload"]["method"], "message_check")

        verdict_list = self.client.get("/verdict")
        sessions = verdict_list.json()["sessions"]
        self.assertEqual(sessions[0]["method"], "message_check")


if __name__ == "__main__":
    unittest.main()
