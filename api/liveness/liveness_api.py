
import cv2
import mediapipe as mp
import numpy as np
import speech_recognition as sr

import random
import re
import subprocess
import tempfile
import os
import math

from pathlib import Path

import imageio_ffmpeg


# ============================================================
# SETTINGS
# ============================================================

PROJECT_FOLDER = Path(__file__).resolve().parent

FACE_MODEL = PROJECT_FOLDER / "face_landmarker.task"
HAND_MODEL = PROJECT_FOLDER / "hand_landmarker.task"

MAX_VIDEO_SIZE = 100 * 1024 * 1024  # 100 MB

FACE_TIME_LIMIT = 15
HAND_HOLD_TIME = 0.5

EAR_THRESHOLD = 0.21

LEFT_EYE = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33, 160, 158, 133, 153, 144]

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]


# ============================================================
# AVAILABLE CHALLENGES
# ============================================================

TASK_POOL = [
    {
        "module": "FACE",
        "task": "LEFT",
        "instruction": "Turn your head LEFT"
    },
    {
        "module": "FACE",
        "task": "RIGHT",
        "instruction": "Turn your head RIGHT"
    },
    {
        "module": "FACE",
        "task": "UP",
        "instruction": "Look UP"
    },
    {
        "module": "FACE",
        "task": "DOWN",
        "instruction": "Look DOWN"
    },

    {
        "module": "HAND",
        "task": "THUMBS UP",
        "instruction": "Show a thumbs up"
    },
    {
        "module": "HAND",
        "task": "ONE FINGER",
        "instruction": "Raise one finger"
    },
    {
        "module": "HAND",
        "task": "PEACE SIGN",
        "instruction": "Show a peace sign"
    },
    {
        "module": "HAND",
        "task": "OPEN PALM",
        "instruction": "Show an open palm"
    },

    {
        "module": "SPEECH",
        "task": "Today is a beautiful day",
        "instruction": "Say: Today is a beautiful day"
    },
    {
        "module": "SPEECH",
        "task": "I am testing my voice",
        "instruction": "Say: I am testing my voice"
    },
    {
        "module": "SPEECH",
        "task": "Technology is changing the world",
        "instruction": "Say: Technology is changing the world"
    },
    {
        "module": "SPEECH",
        "task": "I enjoy learning new things",
        "instruction": "Say: I enjoy learning new things"
    },
    {
        "module": "SPEECH",
        "task": "Practice makes progress",
        "instruction": "Say: Practice makes progress"
    },
    {
        "module": "SPEECH",
        "task": "I am proving that I am human",
        "instruction": "Say: I am proving that I am human"
    }
]


# ============================================================
# STEP 1: SELECT TWO RANDOM CHALLENGES
# ============================================================

def create_liveness_challenge():

    selected = random.sample(TASK_POOL, 2)

    return [
        {
            "module": task["module"],
            "task": task["task"],
            "instruction": task["instruction"]
        }
        for task in selected
    ]


# ============================================================
# TEXT CLEANING FOR SPEECH
# ============================================================

def clean_text(text):

    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", "", text)

    return " ".join(text.split())


# ============================================================
# FACE DETECTION FUNCTIONS
# ============================================================

def calculate_ear(landmarks, eye_points, width, height):

    points = []

    for index in eye_points:

        landmark = landmarks[index]

        x = int(landmark.x * width)
        y = int(landmark.y * height)

        points.append((x, y))

    vertical_1 = math.dist(points[1], points[5])
    vertical_2 = math.dist(points[2], points[4])
    horizontal = math.dist(points[0], points[3])

    if horizontal == 0:
        return 0

    return (vertical_1 + vertical_2) / (2 * horizontal)


def detect_head_direction(landmarks):

    nose_x = landmarks[1].x

    left_face_x = landmarks[234].x
    right_face_x = landmarks[454].x

    face_center_x = (left_face_x + right_face_x) / 2

    horizontal_difference = nose_x - face_center_x

    if horizontal_difference < -0.025:
        horizontal_direction = "RIGHT"

    elif horizontal_difference > 0.025:
        horizontal_direction = "LEFT"

    else:
        horizontal_direction = "CENTER"

    nose_y = landmarks[1].y

    forehead_y = landmarks[10].y
    chin_y = landmarks[152].y

    face_center_y = (forehead_y + chin_y) / 2

    vertical_difference = nose_y - face_center_y

    if vertical_difference < -0.035:
        vertical_direction = "UP"

    elif vertical_difference > 0.035:
        vertical_direction = "DOWN"

    else:
        vertical_direction = "CENTER"

    return horizontal_direction, vertical_direction


def check_face_challenge(video_path, start_time, end_time, task):

    if not FACE_MODEL.exists():
        return False

    options = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(
            model_asset_path=str(FACE_MODEL)
        ),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_faces=1
    )

    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        return False

    fps = cap.get(cv2.CAP_PROP_FPS)

    if not fps or fps <= 0:
        cap.release()
        return False

    start_position_detected = False
    challenge_passed = False

    frame_step = max(1, int(fps / 10))

    cap.set(
        cv2.CAP_PROP_POS_MSEC,
        start_time * 1000
    )

    frame_index = int(start_time * fps)

    try:

        with mp.tasks.vision.FaceLandmarker.create_from_options(
            options
        ) as landmarker:

            while True:

                success, frame = cap.read()

                if not success:
                    break

                current_time = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000

                if current_time > end_time:
                    break

                if frame_index % frame_step != 0:
                    frame_index += 1
                    continue

                height, width, _ = frame.shape

                rgb_frame = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                rgb_frame = np.ascontiguousarray(rgb_frame)

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb_frame
                )

                timestamp = max(1, int(current_time * 1000))

                results = landmarker.detect_for_video(
                    mp_image,
                    timestamp
                )

                if results.face_landmarks:

                    landmarks = results.face_landmarks[0]

                    left_ear = calculate_ear(
                        landmarks,
                        LEFT_EYE,
                        width,
                        height
                    )

                    right_ear = calculate_ear(
                        landmarks,
                        RIGHT_EYE,
                        width,
                        height
                    )

                    # Keep the blink calculation available
                    # for later improvements.
                    ear = (left_ear + right_ear) / 2

                    horizontal, vertical = detect_head_direction(
                        landmarks
                    )

                    if not start_position_detected:

                        if (
                            horizontal == "CENTER"
                            and vertical == "CENTER"
                        ):
                            start_position_detected = True

                    else:

                        if task == "LEFT" and horizontal == "LEFT":
                            challenge_passed = True

                        elif task == "RIGHT" and horizontal == "RIGHT":
                            challenge_passed = True

                        elif task == "UP" and vertical == "UP":
                            challenge_passed = True

                        elif task == "DOWN" and vertical == "DOWN":
                            challenge_passed = True

                if challenge_passed:
                    break

                frame_index += 1

    except Exception:
        return False

    finally:
        cap.release()

    return challenge_passed


# ============================================================
# HAND DETECTION FUNCTIONS
# ============================================================

def detect_gesture(landmarks):

    thumb_up = landmarks[4].y < landmarks[3].y
    index_up = landmarks[8].y < landmarks[6].y
    middle_up = landmarks[12].y < landmarks[10].y
    ring_up = landmarks[16].y < landmarks[14].y
    pinky_up = landmarks[20].y < landmarks[18].y

    if (
        thumb_up
        and not index_up
        and not middle_up
        and not ring_up
        and not pinky_up
    ):
        return "THUMBS UP"

    if (
        index_up
        and not middle_up
        and not ring_up
        and not pinky_up
    ):
        return "ONE FINGER"

    if (
        index_up
        and middle_up
        and not ring_up
        and not pinky_up
    ):
        return "PEACE SIGN"

    if (
        thumb_up
        and index_up
        and middle_up
        and ring_up
        and pinky_up
    ):
        return "OPEN PALM"

    return "UNKNOWN"


def check_hand_challenge(video_path, start_time, end_time, task):

    if not HAND_MODEL.exists():
        return False

    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(
            model_asset_path=str(HAND_MODEL)
        ),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=1
    )

    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        return False

    fps = cap.get(cv2.CAP_PROP_FPS)

    if not fps or fps <= 0:
        cap.release()
        return False

    frame_step = max(1, int(fps / 10))

    cap.set(
        cv2.CAP_PROP_POS_MSEC,
        start_time * 1000
    )

    frame_index = int(start_time * fps)

    gesture_start = None
    last_detected_time = None
    challenge_passed = False

    try:

        with mp.tasks.vision.HandLandmarker.create_from_options(
            options
        ) as landmarker:

            while True:

                success, frame = cap.read()

                if not success:
                    break

                current_time = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000

                if current_time > end_time:
                    break

                if frame_index % frame_step != 0:
                    frame_index += 1
                    continue

                rgb_frame = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                rgb_frame = np.ascontiguousarray(rgb_frame)

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb_frame
                )

                timestamp = max(1, int(current_time * 1000))

                results = landmarker.detect_for_video(
                    mp_image,
                    timestamp
                )

                detected = "UNKNOWN"

                if results.hand_landmarks:

                    detected = detect_gesture(
                        results.hand_landmarks[0]
                    )

                if detected == task:

                    if (
                        gesture_start is None
                        or last_detected_time is None
                        or current_time - last_detected_time > 0.5
                    ):
                        gesture_start = current_time

                    last_detected_time = current_time

                    if current_time - gesture_start >= HAND_HOLD_TIME:
                        challenge_passed = True
                        break

                else:

                    gesture_start = None
                    last_detected_time = None

                frame_index += 1

    except Exception:
        return False

    finally:
        cap.release()

    return challenge_passed


# ============================================================
# AUDIO EXTRACTION
# ============================================================

def extract_audio(video_path, audio_path, start_time, end_time):

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    duration = end_time - start_time

    # Seek after opening the input. This is more reliable for WebM/Opus
    # recordings that can contain unusual or negative audio timestamps.
    command = [
        ffmpeg,
        "-y",
        "-i", str(video_path),
        "-ss", str(start_time),
        "-t", str(duration),
        "-map", "0:a:0",
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        "-af", "aresample=async=1:first_pts=0",
        "-c:a", "pcm_s16le",
        str(audio_path)
    ]

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    return result.returncode == 0 and audio_path.exists()
# ============================================================
# SPEECH CHALLENGE
# ============================================================

def check_speech_challenge(video_path, start_time, end_time, task, folder):

    audio_path = folder / "challenge_audio.wav"

    if not extract_audio(
        video_path,
        audio_path,
        start_time,
        end_time
    ):
        return False

    recognizer = sr.Recognizer()

    try:

        with sr.AudioFile(str(audio_path)) as source:

            audio = recognizer.record(source)

        recognized_text = recognizer.recognize_google(audio)

        expected = clean_text(task)
        received = clean_text(recognized_text)

        return received == expected

    except (
        sr.UnknownValueError,
        sr.RequestError,
        Exception
    ):
        return False

    finally:

        if audio_path.exists():
            audio_path.unlink()


# ============================================================
# VIDEO CONVERSION
# ============================================================

def convert_video(input_path, output_path):

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    command = [
        ffmpeg,
        "-y",
        "-fflags", "+genpts",
        "-i", str(input_path),
        "-map", "0:v:0",
        "-an",
        "-vf", "fps=30",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-pix_fmt", "yuv420p",
        "-fps_mode", "cfr",
        "-r", "30",
        "-movflags", "+faststart",
        str(output_path)
    ]

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    return result.returncode == 0 and output_path.exists()
# ============================================================
# STEP 2: VERIFY UPLOADED VIDEO
# ============================================================

def verify_liveness(video_bytes, selected_tasks):

    """
    INPUT:
        video_bytes:
            Complete uploaded video containing camera and audio.

        selected_tasks:
            Two challenge dictionaries.

            Each dictionary must contain:
                module
                task
                start_time
                end_time

            Times are seconds from the beginning of the video.

    OUTPUT:
        True  = both challenges passed.
        False = failed or invalid verification.
    """

    if not isinstance(video_bytes, bytes):
        return False

    if not video_bytes or len(video_bytes) > MAX_VIDEO_SIZE:
        return False

    if not isinstance(selected_tasks, list) or len(selected_tasks) != 2:
        return False

    # Validate challenge information.
    valid_tasks = {
        (item["module"], item["task"])
        for item in TASK_POOL
    }

    for challenge in selected_tasks:

        if not isinstance(challenge, dict):
            return False

        module = challenge.get("module")
        task = challenge.get("task")

        if (module, task) not in valid_tasks:
            return False

        try:
            start_time = float(challenge["start_time"])
            end_time = float(challenge["end_time"])
        except (KeyError, TypeError, ValueError):
            return False

        if (
            not math.isfinite(start_time)
            or not math.isfinite(end_time)
            or start_time < 0
            or end_time <= start_time
        ):
            return False

    # Check that the two challenges do not overlap.
    first_start = float(selected_tasks[0]["start_time"])
    first_end = float(selected_tasks[0]["end_time"])

    second_start = float(selected_tasks[1]["start_time"])
    second_end = float(selected_tasks[1]["end_time"])

    if first_end > second_start:
        return False

    try:

        with tempfile.TemporaryDirectory() as temporary_folder:

            folder = Path(temporary_folder)

            original_video = folder / "uploaded_video"
            processed_video = folder / "processed_video.mp4"

            # Save uploaded bytes temporarily.
            original_video.write_bytes(video_bytes)

            # Convert video into a format OpenCV can process.
            if not convert_video(
                original_video,
                processed_video
            ):
                return False

            cap = cv2.VideoCapture(str(processed_video))

            if not cap.isOpened():
                cap.release()
                return False

            duration = (
                cap.get(cv2.CAP_PROP_FRAME_COUNT)
                / max(cap.get(cv2.CAP_PROP_FPS), 1)
            )

            cap.release()

            if first_end > duration or second_end > duration:
                return False

            # Run both challenges in their recorded time windows.
            for challenge in selected_tasks:

                module = challenge["module"]
                task = challenge["task"]

                start_time = float(challenge["start_time"])
                end_time = float(challenge["end_time"])

                if module == "FACE":

                    passed = check_face_challenge(
                        processed_video,
                        start_time,
                        end_time,
                        task
                    )

                elif module == "HAND":

                    passed = check_hand_challenge(
                        processed_video,
                        start_time,
                        end_time,
                        task
                    )

                elif module == "SPEECH":

                    passed = check_speech_challenge(
                        original_video,
                        start_time,
                        end_time,
                        task,
                        folder
                    )

                else:
                    return False

                # Stop immediately if either challenge fails.
                if not passed:
                    return False

            return True

    except Exception:
        return False