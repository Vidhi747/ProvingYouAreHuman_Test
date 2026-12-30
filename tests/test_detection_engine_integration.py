import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np

from api.detection_engine.aggregation import aggregate_frame_scores
from api.detection_engine.audio import (
    AASIST_SAMPLE_RATE,
    AASIST_WINDOW_SAMPLES,
    prepare_aasist_waveform,
)
from api.detection_engine.frames import (
    evenly_spaced_indices,
    is_valid_frame,
    preprocess_frame,
)
from api.detection_engine.inference import ModelUnavailableError, VideoDetector
from api.detection_service import validate_video_filename


class FakeCapture:
    def __init__(self, frames, metadata=0, opened=True):
        self.frames = frames
        self.metadata = metadata
        self.opened = opened
        self.position = 0
        self.released = False

    def isOpened(self):
        return self.opened

    def get(self, prop):
        if prop == cv2.CAP_PROP_FRAME_COUNT:
            return self.metadata
        if prop == cv2.CAP_PROP_FPS:
            return 25.0
        if prop == cv2.CAP_PROP_FRAME_WIDTH:
            return self.frames[0].shape[1] if self.frames else 0
        if prop == cv2.CAP_PROP_FRAME_HEIGHT:
            return self.frames[0].shape[0] if self.frames else 0
        if prop == cv2.CAP_PROP_POS_MSEC:
            return max(0, self.position - 1) * 40.0
        return 0

    def read(self):
        if self.position >= len(self.frames):
            return False, None
        frame = self.frames[self.position]
        self.position += 1
        return True, frame

    def release(self):
        self.released = True


class DetectionEngineComponentTests(unittest.TestCase):
    def test_evenly_spaced_indices_reject_invalid_limits(self):
        self.assertEqual(evenly_spaced_indices(0, 5), [])
        self.assertEqual(evenly_spaced_indices(11, 4), [0, 3, 7, 10])
        for frame_count, sample_count in ((-1, 2), (3, 0), (True, 2), (3, False)):
            with self.subTest(frame_count=frame_count, sample_count=sample_count):
                with self.assertRaises(ValueError):
                    evenly_spaced_indices(frame_count, sample_count)

    def test_frame_validation_and_preprocessing(self):
        rgb = np.zeros((4, 6, 3), dtype=np.uint8)
        rgb[:, :, 0] = 255
        self.assertTrue(is_valid_frame(rgb))
        result = preprocess_frame(rgb, size=8)
        self.assertEqual(result.shape, (8, 8, 3))
        self.assertEqual(result.dtype, np.float32)
        self.assertGreaterEqual(float(result.min()), -1.0)
        self.assertLessEqual(float(result.max()), 1.0)

    def test_aasist_window_contract(self):
        short = np.array([0.25, -0.5], dtype=np.float32)
        prepared = prepare_aasist_waveform(short, AASIST_SAMPLE_RATE)
        self.assertEqual(prepared.shape, (AASIST_WINDOW_SAMPLES,))
        np.testing.assert_array_equal(prepared[:6], [0.25, -0.5] * 3)
        for waveform, rate in (
            (np.zeros(10, dtype=np.float64), 16000),
            (np.array([], dtype=np.float32), 16000),
            (np.array([1.01], dtype=np.float32), 16000),
            (np.ones(10, dtype=np.float32), 44100),
        ):
            with self.subTest(rate=rate):
                with self.assertRaises(ValueError):
                    prepare_aasist_waveform(waveform, rate)

    def test_probability_aggregation_and_unavailable_video_detector(self):
        self.assertAlmostEqual(aggregate_frame_scores([0.2, np.float32(0.4), 0.6]), 0.4)
        for values in ([], [1.1], [float("nan")], ["0.2"], [True]):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    aggregate_frame_scores(values)

        detector = VideoDetector()
        with self.assertRaises(ModelUnavailableError):
            detector.predict_fake_probability(np.zeros((2, 2, 3), dtype=np.float32))

    def test_video_service_validation(self):
        self.assertEqual(validate_video_filename("clip.MP4"), ".mp4")
        with self.assertRaisesRegex(ValueError, "Unsupported format"):
            validate_video_filename("clip.txt")

    def test_syncnet_mfcc_and_pipeline_continuity_are_native_evidence(self):
        from api.detection_engine.syncnet import SyncNetV2
        from api.detection_engine.pipeline import _longest_continuous_single_face_run
        from api.detection_engine.frames import SampledFrame, SampledVideo, VideoMetadata
        from api.detection_engine.landmarks import FaceLandmark, LandmarkFrame

        audio = np.zeros(16_000, dtype=np.float32)
        mfcc = SyncNetV2.mfcc(audio)
        self.assertEqual(mfcc.shape[0], 13)
        self.assertTrue(np.isfinite(mfcc).all())

        image = np.zeros((20, 20, 3), dtype=np.uint8)
        frames = tuple(
            SampledFrame(index, index / 25.0, image.copy())
            for index in range(8)
        )
        video = SampledVideo(
            VideoMetadata("memory", 25.0, 20, 20, 8, 8 / 25.0),
            frames,
        )
        points = np.zeros((478, 3), dtype=np.float32)
        points[:, :2] = 0.5
        landmarks = tuple(
            LandmarkFrame(index, index / 25.0, (FaceLandmark(points, (),),))
            for index in range(8)
        )
        longest = _longest_continuous_single_face_run(video, landmarks)
        self.assertEqual(longest, (0, 8))

    def test_media_foundation_resource_budget_and_external_asset_loading(self):
        from api.detection_engine.media_foundation import _check_spool_capacity
        from api.detection_engine.media_foundation import MediaFoundationResourceLimitError
        from api.detection_engine.pipeline import DetectionEngine

        _check_spool_capacity(90, 10, 100, 10)
        with self.assertRaises(MediaFoundationResourceLimitError):
            _check_spool_capacity(91, 10, 100, 100)

        with tempfile.TemporaryDirectory() as temp_dir:
            engine = DetectionEngine.from_pretrained_assets(temp_dir)
            self.assertIsNone(engine.xception)
            self.assertIsNone(engine.aasist)
            self.assertIsNone(engine.syncnet)
            self.assertIn("xception", engine.unavailable_reasons)

    def test_voice_and_video_routes_fail_closed_without_assets(self):
        from fastapi.testclient import TestClient
        from api.main import app

        client = TestClient(app)
        voice = client.post(
            "/detect/voice",
            files={"file": ("clip.wav", b"not pcm", "audio/wav")},
        )
        self.assertEqual(voice.status_code, 422)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
            wav_path = Path(wav_file.name)
        try:
            with wave.open(str(wav_path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(np.zeros(1600, dtype=np.int16).tobytes())
            valid_voice = client.post(
                "/detect/voice",
                files={"file": ("clip.wav", wav_path.read_bytes(), "audio/wav")},
            )
            self.assertEqual(valid_voice.status_code, 503)
            self.assertIn("AASIST checkpoint", valid_voice.json()["detail"])
        finally:
            wav_path.unlink(missing_ok=True)

        video = client.post(
            "/detect/video",
            files={"file": ("clip.txt", b"invalid", "text/plain")},
        )
        self.assertEqual(video.status_code, 422)

        challenge = client.get("/liveness/challenge", params={"sessionId": "sess-test"})
        self.assertEqual(challenge.status_code, 200)
        self.assertEqual(len(challenge.json()["tasks"]), 2)


if __name__ == "__main__":
    unittest.main()
