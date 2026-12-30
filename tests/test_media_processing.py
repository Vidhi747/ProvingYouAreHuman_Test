import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np

from api.media.frame_sampling import (
    VideoFrameSamplingError,
    evenly_spaced_indices,
    is_valid_frame,
    sample_video_frames,
)


class FakeCapture:
    def __init__(self, frames, metadata=0, opened=True, fail_at=None):
        self.frames = frames
        self.metadata = metadata
        self.opened = opened
        self.fail_at = fail_at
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
        if self.fail_at == self.position or self.position >= len(self.frames):
            return False, None
        frame = self.frames[self.position]
        self.position += 1
        return True, frame

    def release(self):
        self.released = True


class FrameSamplingTests(unittest.TestCase):
    def test_evenly_spaced_indices_and_input_validation(self):
        self.assertEqual(evenly_spaced_indices(0, 5), [])
        self.assertEqual(evenly_spaced_indices(3, 8), [0, 1, 2])
        self.assertEqual(evenly_spaced_indices(5, 1), [0])
        self.assertEqual(evenly_spaced_indices(10, 6), [0, 2, 4, 5, 7, 9])
        for frame_count, sample_count in ((-1, 2), (3, 0), (True, 2), (3, False)):
            with self.subTest(frame_count=frame_count, sample_count=sample_count):
                with self.assertRaises(ValueError):
                    evenly_spaced_indices(frame_count, sample_count)

    def test_frame_validation_rejects_invalid_shapes_and_dtypes(self):
        self.assertFalse(is_valid_frame(None))
        self.assertFalse(is_valid_frame(np.zeros((4, 4), dtype=np.uint8)))
        self.assertFalse(is_valid_frame(np.zeros((2, 2, 3), dtype=np.float32)))
        self.assertTrue(is_valid_frame(np.zeros((2, 2, 3), dtype=np.uint8)))

    def test_sampled_video_uses_actual_count_and_releases_captures(self):
        frames = [np.full((2, 3, 3), i, dtype=np.uint8) for i in range(5)]
        first = FakeCapture(frames, metadata=99)
        second = FakeCapture(frames, metadata=99)
        with patch(
            "api.media.frame_sampling.cv2.VideoCapture",
            side_effect=[first, second],
        ):
            result = sample_video_frames("mock.mp4", sample_count=3)

        self.assertEqual(result.metadata.frame_count, 5)
        self.assertEqual([frame.frame_index for frame in result.frames], [0, 2, 4])
        self.assertEqual([frame.timestamp_seconds for frame in result.frames], [0.0, 0.08, 0.16])
        self.assertTrue(all(frame.rgb.dtype == np.uint8 for frame in result.frames))
        self.assertTrue(all(frame.rgb.flags.c_contiguous for frame in result.frames))
        self.assertTrue(first.released)
        self.assertTrue(second.released)

    def test_unreadable_and_empty_videos_fail_clearly(self):
        unopened = FakeCapture([], opened=False)
        with patch("api.media.frame_sampling.cv2.VideoCapture", return_value=unopened):
            with self.assertRaisesRegex(VideoFrameSamplingError, "Unreadable video"):
                sample_video_frames("missing.mp4")
        self.assertTrue(unopened.released)

        empty = FakeCapture([], metadata=10)
        with patch("api.media.frame_sampling.cv2.VideoCapture", return_value=empty):
            with self.assertRaisesRegex(VideoFrameSamplingError, "no decodable frames"):
                sample_video_frames("empty.mp4")
        self.assertTrue(empty.released)


if __name__ == "__main__":
    unittest.main()
