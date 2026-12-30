import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

_test_root = tempfile.TemporaryDirectory(prefix="pyah-live-test-")
_private_key = ed25519.Ed25519PrivateKey.generate()
os.environ["VERDICT_PRIVATE_KEY"] = _private_key.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption(),
).decode()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api import db

db.DB_PATH = Path(_test_root.name) / "audit.sqlite3"

from fastapi import HTTPException
from starlette.datastructures import UploadFile

from api import main
from api.detection_engine.media_foundation import MediaFoundationDecodeError
from api.detection_engine.pipeline import (
    ComponentState,
    DetectionEngine,
    _xception_scoring_frame_indices,
)
from api import detection_service


def _report(
    video_state=ComponentState.AVAILABLE,
    audio_state=ComponentState.AVAILABLE,
    sync_state=ComponentState.AVAILABLE,
    sync_reason=None,
):
    component = lambda state, **values: SimpleNamespace(
        state=state,
        reason=values.pop("reason", "model unavailable"),
        **values,
    )
    return SimpleNamespace(
        faces=component(ComponentState.AVAILABLE, detected_faces=1),
        video=component(
            video_state,
            result=(
                SimpleNamespace(video_fake_probability=0.7, frame_fake_probabilities=(0.6, 0.8))
                if video_state == ComponentState.AVAILABLE else None
            ),
        ),
        audio=component(
            audio_state,
            mean_spoof_probability=0.4 if audio_state == ComponentState.AVAILABLE else None,
            waveform_sample_rate=16000,
            segment_start_seconds=(0.0,),
            segment_spoof_probabilities=(0.4,),
        ),
        sync=component(
            sync_state,
            reason=sync_reason or (
                "SyncNet requires at least seven consecutive 25 fps frames with one valid face."
                if sync_state == ComponentState.SKIPPED else "model unavailable"
            ),
            result=(
                SimpleNamespace(
                    offset_frames=2,
                    minimum_distance=0.3,
                    confidence=0.1,
                    comparison_count=4,
                )
                if sync_state == ComponentState.AVAILABLE else None
            ),
        ),
        sampled_video=SimpleNamespace(
            metadata=SimpleNamespace(duration_seconds=5.5, fps=25.0, frame_count=137)
        ),
        close=Mock(),
    )


class LiveDetectionEndpointTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path(_test_root.name) / f"request-{self.id().split('.')[-1]}"
        self.temp_dir.mkdir()
        self.temp_patch = patch.object(main, "TEMP_DIR", self.temp_dir)
        self.temp_patch.start()

    def tearDown(self):
        self.temp_patch.stop()

    def _upload(self):
        return UploadFile(filename="recording.webm", file=io.BytesIO(b"recorded-media"))

    def _normalize(self, source, destination):
        destination.write_bytes(b"normalized-media")

    def _response_for_report(self, report, analysis_id):
        with patch.object(main, "normalize_live_window", side_effect=self._normalize), patch.object(
            main, "analyze_mp4", return_value=report
        ):
            return main.detect_live_window(self._upload(), "test-session", 1, analysis_id)

    def test_returns_real_evidence_and_removes_request_files(self):
        report = _report()
        analysis_id = "fdf47e4260ba4edca6ab5fb6f27c4aa5"
        db.create_session("test-session", status="active")
        response = self._response_for_report(report, analysis_id)

        self.assertEqual(response.xceptionFakeProbability, 0.7)
        self.assertEqual(response.aasistMeanSpoofProbability, 0.4)
        self.assertEqual(response.syncnetOffsetMilliseconds, 80)
        self.assertEqual(response.assessmentStatus, "complete")
        self.assertEqual(response.videoStatus, "available")
        self.assertEqual(response.soundStatus, "available")
        self.assertEqual(response.lipSyncStatus, "available")
        self.assertEqual(response.signedVerdict["status"], "REVIEW")
        dashboard = main.list_admin_sessions()
        saved = next(item for item in dashboard["sessions"] if item["sessionId"] == "test-session")
        self.assertEqual(saved["verdict"], "REVIEW")
        self.assertEqual(saved["status"], "completed")
        self.assertEqual(main.get_live_window_progress(analysis_id)["state"], "completed")
        self.assertEqual(main.get_live_window_progress(analysis_id)["progress"], 100)
        self.assertEqual(list(self.temp_dir.iterdir()), [])
        report.close.assert_called_once()

    def test_unavailable_video_model_returns_partial_evidence_and_cleans_files(self):
        report = _report(video_state=ComponentState.UNAVAILABLE)
        analysis_id = "01d6d96f4ead47e2aee3d0e9f4dfc4be"
        response = self._response_for_report(report, analysis_id)

        self.assertEqual(response.assessmentStatus, "partial")
        self.assertEqual(response.videoStatus, "unavailable")
        self.assertIsNone(response.xceptionFakeProbability)
        self.assertEqual(response.soundStatus, "available")
        self.assertEqual(response.lipSyncStatus, "available")
        self.assertEqual(main.get_live_window_progress(analysis_id)["state"], "completed")
        self.assertEqual(list(self.temp_dir.iterdir()), [])
        report.close.assert_called_once()

    def test_video_and_sound_results_survive_skipped_lip_sync(self):
        report = _report(sync_state=ComponentState.SKIPPED)
        response = self._response_for_report(report, "4f4d45ba01114d9c9b0022622c6422ef")

        self.assertEqual(response.assessmentStatus, "partial")
        self.assertEqual(response.videoStatus, "available")
        self.assertEqual(response.soundStatus, "available")
        self.assertEqual(response.lipSyncStatus, "skipped")
        self.assertEqual(response.xceptionFakeProbability, 0.7)
        self.assertEqual(response.aasistMeanSpoofProbability, 0.4)
        self.assertIsNone(response.syncnetOffsetMilliseconds)
        self.assertIn("consecutive frames", response.lipSyncReason)

    def test_sound_and_lip_sync_survive_failed_video_analysis(self):
        report = _report(video_state=ComponentState.FAILED)
        response = self._response_for_report(report, "1bedac725b634023a359256a51e26e24")

        self.assertEqual(response.assessmentStatus, "partial")
        self.assertEqual(response.videoStatus, "failed")
        self.assertIsNone(response.xceptionFakeProbability)
        self.assertEqual(response.soundStatus, "available")
        self.assertEqual(response.lipSyncStatus, "available")

    def test_only_one_successful_module_is_returned_without_placeholder_scores(self):
        report = _report(
            video_state=ComponentState.UNAVAILABLE,
            sync_state=ComponentState.SKIPPED,
        )
        response = self._response_for_report(report, "d08cd9b0366f456e97efb03ed13d1252")

        self.assertEqual(response.assessmentStatus, "partial")
        self.assertIsNone(response.xceptionFakeProbability)
        self.assertEqual(response.aasistMeanSpoofProbability, 0.4)
        self.assertIsNone(response.syncnetMinimumDistance)
        self.assertEqual(response.soundStatus, "available")

    def test_all_module_failures_return_terminal_unavailable_assessment(self):
        report = _report(
            video_state=ComponentState.FAILED,
            audio_state=ComponentState.FAILED,
            sync_state=ComponentState.FAILED,
        )
        response = self._response_for_report(report, "6ad5d5ef2f66478d9cdb6ec67f86066c")

        self.assertEqual(response.assessmentStatus, "unavailable")
        self.assertEqual(response.videoStatus, "failed")
        self.assertEqual(response.soundStatus, "failed")
        self.assertEqual(response.lipSyncStatus, "failed")
        self.assertIsNone(response.xceptionFakeProbability)
        self.assertIsNone(response.aasistMeanSpoofProbability)
        self.assertIsNone(response.syncnetMinimumDistance)
        self.assertEqual(main.get_live_window_progress("6ad5d5ef2f66478d9cdb6ec67f86066c")["progress"], 100)

    def test_module_timeout_is_returned_as_failed_without_discarding_other_evidence(self):
        report = _report(sync_state=ComponentState.FAILED)
        report.sync.reason = "inference timed out"
        response = self._response_for_report(report, "d222c673cc764c5c806860be8a1cf4e8")

        self.assertEqual(response.lipSyncStatus, "failed")
        self.assertEqual(response.videoStatus, "available")
        self.assertEqual(response.soundStatus, "available")
        self.assertEqual(response.assessmentStatus, "partial")
        self.assertIn("timed out", response.lipSyncReason)

    def test_retry_after_partial_result_produces_a_fresh_complete_response(self):
        partial = self._response_for_report(
            _report(sync_state=ComponentState.SKIPPED),
            "a253abc276ce4c60ab44da3dbce8bc17",
        )
        retried = self._response_for_report(
            _report(),
            "4ed4500ce30d4c96abbc97e89f5b781e",
        )

        self.assertEqual(partial.assessmentStatus, "partial")
        self.assertEqual(retried.assessmentStatus, "complete")
        self.assertIsNotNone(retried.syncnetMinimumDistance)

    def test_complete_live_scores_use_existing_verify_review_reject_thresholds(self):
        for video_score, sound_score, expected in (
            (0.2, 0.2, "VERIFY"),
            (0.5, 0.5, "REVIEW"),
            (0.8, 0.8, "REJECT"),
        ):
            verdict = main._build_live_window_verdict(
                session_id=f"fusion-{expected}",
                assessment_status="complete",
                video_score=video_score,
                sound_score=sound_score,
                lip_sync_offset_ms=0,
                lip_sync_distance=0.1,
                module_reasons=[],
            )
            self.assertEqual(verdict["status"], expected)

    def test_duplicate_analysis_id_is_rejected_before_running_inference_again(self):
        report = _report()
        analysis_id = "01efcb4307c74ac4a3d2e77b9e7f16d0"
        analyze = Mock(return_value=report)
        with patch.object(main, "normalize_live_window", side_effect=self._normalize), patch.object(
            main, "analyze_mp4", analyze
        ):
            main.detect_live_window(self._upload(), "test-session", 1, analysis_id)
            with self.assertRaises(HTTPException) as raised:
                main.detect_live_window(self._upload(), "test-session", 1, analysis_id)

        self.assertEqual(raised.exception.status_code, 409)
        analyze.assert_called_once()

    def test_analysis_is_rejected_while_another_inference_owns_the_slot(self):
        self.assertTrue(detection_service.ANALYSIS_SLOT.acquire(blocking=False))
        try:
            with self.assertRaises(detection_service.DetectionAnalysisBusyError):
                detection_service.analyze_mp4(Path("unused.mp4"))
        finally:
            detection_service.ANALYSIS_SLOT.release()

    def test_live_request_rejects_busy_slot_before_writing_or_normalizing_media(self):
        analysis_id = "883e3678060d41ee9bf44de50f3eadd9"
        normalize = Mock(side_effect=self._normalize)
        self.assertTrue(detection_service.ANALYSIS_SLOT.acquire(blocking=False))
        try:
            with patch.object(main, "normalize_live_window", normalize):
                with self.assertRaises(HTTPException) as raised:
                    main.detect_live_window(self._upload(), "test-session", 1, analysis_id)
        finally:
            detection_service.ANALYSIS_SLOT.release()

        self.assertEqual(raised.exception.status_code, 429)
        normalize.assert_not_called()
        self.assertEqual(list(self.temp_dir.iterdir()), [])

    def test_unreadable_media_is_a_client_error_and_cleans_files(self):
        analysis_id = "f31fd969a9d14856ad7081112c7eebbd"
        with patch.object(main, "normalize_live_window", side_effect=self._normalize), patch.object(
            main, "analyze_mp4", side_effect=MediaFoundationDecodeError("missing audio stream")
        ):
            with self.assertRaises(HTTPException) as raised:
                main.detect_live_window(self._upload(), "test-session", 1, analysis_id)

        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(list(self.temp_dir.iterdir()), [])

    def test_frame_spool_closes_if_initial_resampling_fails(self):
        container = SimpleNamespace(close=Mock())
        with patch("api.detection_engine.pipeline.decode_mp4", return_value=container), patch(
            "api.detection_engine.pipeline.resample_video_25fps",
            side_effect=RuntimeError("invalid frame timestamps"),
        ):
            with self.assertRaises(RuntimeError):
                DetectionEngine().run("unused.mp4")

        container.close.assert_called_once()

    def test_xception_uses_sparse_frames_without_changing_syncnet_sampling(self):
        frames = tuple(SimpleNamespace(frame_index=index) for index in range(137))

        self.assertEqual(
            _xception_scoring_frame_indices(frames),
            frozenset(range(0, 137, 10)),
        )


class LiveDetectionProgressTests(unittest.TestCase):
    def test_pipeline_reports_completed_processing_stages_in_order(self):
        container = SimpleNamespace(
            audio_source_sample_rate=16000,
            audio_source_channels=1,
            close=Mock(),
        )
        sampled = SimpleNamespace(frames=(), metadata=SimpleNamespace(fps=25.0))
        progress = []

        with patch("api.detection_engine.pipeline.decode_mp4", return_value=container), patch(
            "api.detection_engine.pipeline.resample_video_25fps",
            return_value=(sampled, (), ()),
        ), patch(
            "api.detection_engine.pipeline.rebase_embedded_audio",
            return_value=np.zeros(16000, dtype=np.float32),
        ):
            report = DetectionEngine().run(
                "unused.mp4",
                progress_callback=lambda value, message: progress.append((value, message)),
            )

        report.close()
        self.assertEqual(
            [value for value, _ in progress],
            [25, 38, 38, 52, 52, 60, 60, 73, 73, 85, 85, 95],
        )
        self.assertTrue(all(message for _, message in progress))


if __name__ == "__main__":
    unittest.main()
