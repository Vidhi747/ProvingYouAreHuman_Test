import asyncio
import json
import uuid
import logging
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

import logging
import threading
import time
from pathlib import Path

import logging
import threading
import time
from pathlib import Path

from api.db import (
    _connect,
    cleanup_expired_records,
    create_session,
    init_db,
    is_verdict_revoked,
    revoke_verdict,
    save_consent,
    save_module_result,
    save_verdict,
    update_session_status,
    withdraw_consent,
)
from api import image_checker
from api.image_checker.endpoint import (
    DEFAULT_MAX_UPLOAD_BYTES,
    apply_review_safeguard,
    build_image_response,
    map_image_error,
    merge_reasons,
    read_upload_bounded,
)
from api.fusion import fuse_scores
from api.messages_checker import check as run_message_check
from api.messages_checker.url_parser import InvalidUrlError
from api.liveness.liveness_api import create_liveness_challenge, verify_liveness
from api.hiring.consent_check import has_valid_consent
from api.hiring.verification_workflow import (
    verification_response,
    fuse_hiring_results,
)
from api.signing import get_public_key_pem, sign_verdict, verify_verdict

from api.detection_schemas import LiveWindowDetectionResponse
from api.detection_engine.media_foundation import MediaFoundationDecodeError
from api.detection_service import (
    MAX_VIDEO_SIZE,
    TEMP_DIR,
    DetectionAnalysisBusyError,
    acquire_analysis_slot,
    analyze_mp4,
    normalize_live_window,
    release_analysis_slot,
)
from api.detection_schemas import (
    SyncNetUploadEvidence,
    VideoDetectionResponse,
    VoiceDetectionResponse,
    VoiceDetectionSegmentEvidence,
)
from api.detection_service import (
    MAX_VIDEO_SIZE,
    TEMP_DIR,
    analyze_mp4,
    analyze_voice_wav,
    validate_video_filename,
    video_metadata,
)


app = FastAPI(title="Proving You're Human - Core API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://provingyouarehuman-mcgonagall-cs30-rfrd.onrender.com",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()

ISSUER = "Proving You're Human Core API"

ACTIVE_CHALLENGES: dict[str, dict] = {}
ACTIVE_FALLBACKS: dict[str, dict] = {}
SESSION_SCENARIOS: dict[str, str] = {}
RECENT_LOGS: list[dict] = []

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _risk_level(status: str) -> str:
    if status == "REJECT":
        return "HIGH"
    if status == "REVIEW":
        return "MEDIUM"
    return "LOW"


def _remove_session_challenges(session_id: str):
    """Remove all active liveness challenges belonging to a session."""
    challenge_ids = [
        challenge_id
        for challenge_id, challenge in ACTIVE_CHALLENGES.items()
        if challenge.get("sessionId") == session_id
    ]

    for challenge_id in challenge_ids:
        ACTIVE_CHALLENGES.pop(challenge_id, None)


async def _read_upload_limited(video: UploadFile) -> bytes:
    """
    Read an uploaded video in chunks and reject it if it exceeds
    the configured maximum upload size.
    """
    video_bytes = bytearray()
    total_size = 0
    chunk_size = 1024 * 1024

    while True:
        chunk = await video.read(chunk_size)

        if not chunk:
            break

        total_size += len(chunk)

        if total_size > MAX_VIDEO_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Video exceeds the maximum allowed upload size.",
            )

        video_bytes.extend(chunk)

    return bytes(video_bytes)


def _build_signed_verdict(
    session_id: str,
    status: str,
    risk_score: float,
    reasons: list[str],
    method: str = "live_call",
    scenario: Optional[str] = "finance",
    expires_minutes: int = 5,
    demo_mode: Optional[bool] = None,
) -> dict:
    now = datetime.now(timezone.utc)
    issued_at = now.isoformat()
    expires_at = (now + timedelta(minutes=expires_minutes)).isoformat()
    verdict_id = f"vrd-{uuid.uuid4().hex[:8]}"

    payload = {
        "verdictId": verdict_id,
        "sessionId": session_id,
        "session_id": session_id,
        "status": status,
        "verdict": status.lower(),
        "risk": risk_score,
        "riskLevel": _risk_level(status),
        "reasons": reasons,
        "issuedAt": issued_at,
        "expiresAt": expires_at,
        "method": method,
        "issuer": ISSUER,
        "scenario": scenario or "finance",
        "demoMode": scenario == "hiring" if demo_mode is None else demo_mode,
    }

    token = sign_verdict(payload, expires_minutes=expires_minutes)

    save_verdict(
        session_id,
        status.lower(),
        risk_score,
        reasons,
        issued_at,
        token,
    )

    return {
        "verdictId": verdict_id,
        "sessionId": session_id,
        "status": status,
        "riskLevel": _risk_level(status),
        "reasons": reasons,
        "issuedAt": issued_at,
        "expiresAt": expires_at,
        "method": method,
        "signature": token,
        "issuer": ISSUER,
        "token": token,
        "scenario": scenario or "finance",
        "demoMode": scenario == "hiring" if demo_mode is None else demo_mode,
    }


def _add_log(
    session_id: str,
    signal: str,
    message: str,
    status: str,
    severity: str,
    channel: str,
):
    RECENT_LOGS.insert(
        0,
        {
            "id": f"evt-{uuid.uuid4().hex[:8]}",
            "sessionId": session_id,
            "timestamp": _now_iso(),
            "signal": signal,
            "message": message,
            "status": status,
            "severity": severity,
            "channel": channel,
        },
    )

    del RECENT_LOGS[30:]


class ConsentRequest(BaseModel):
    decision: Literal["accepted", "declined"]
    scenario: Optional[str] = "finance"
    sessionId: Optional[str] = None
    noticeVersion: str = "v0.1"


class DetectRequest(BaseModel):
    step: int = 1
    scenario: Optional[str] = "finance"


class FallbackInitRequest(BaseModel):
    sessionId: str


class FallbackVerifyRequest(BaseModel):
    fallbackId: str
    sessionId: str
    code: str


class MessageCheckRequest(BaseModel):
    text: Optional[str] = None
    url: Optional[str] = None
    fileName: Optional[str] = None
    fileType: Optional[str] = None
    fileSizeBytes: Optional[int] = None


class VerdictVerifyRequest(BaseModel):
    token: str


@app.get("/")
def home():
    return {
        "status": "running",
        "message": "Core API is live!",
    }


@app.get("/public-key")
def public_key():
    return {
        "algorithm": "Ed25519 (EdDSA)",
        "public_key_pem": get_public_key_pem(),
    }


# ---------------------------------------------------------
# CONSENT
# ---------------------------------------------------------

@app.post("/consent")
def consent(payload: ConsentRequest):
    session_id = payload.sessionId or f"sess-{uuid.uuid4().hex[:8]}"
    consent_id = f"cns-{uuid.uuid4().hex[:8]}"

    SESSION_SCENARIOS[session_id] = payload.scenario or "finance"

    create_session(
        session_id,
        status="active" if payload.decision == "accepted" else "declined",
    )

    save_consent(
        session_id,
        payload.decision,
        payload.noticeVersion,
    )

    # If consent is declined, invalidate any existing challenges.
    if payload.decision == "declined":
        _remove_session_challenges(session_id)

    return {
        "consentId": consent_id,
        "sessionId": session_id,
        "decision": payload.decision,
        "recordedAt": _now_iso(),
        "noticeVersion": payload.noticeVersion,
        "fallbackRequired": payload.decision == "declined",
        "demoMode": False,
    }


@app.post("/consent/withdraw")
def consent_withdraw(
    session_id: str,
    notice_version: str = "v0.1",
):
    # Delete the relevant database records and retain the
    # minimal withdrawal record handled by withdraw_consent().
    withdraw_consent(session_id, notice_version)

    # Also invalidate active challenges held in server memory.
    _remove_session_challenges(session_id)

    return {
        "session_id": session_id,
        "status": "withdrawn",
        "records_deleted": True,
    }


# ---------------------------------------------------------
# VIDEO DETECTION
# ---------------------------------------------------------

@app.post("/detect/video", response_model=VideoDetectionResponse)
def detect_video(file: UploadFile = File(...)):
    """Upload and process media through the integrated Detection Engine."""

    temp_path = None
    report = None

    try:
        suffix = validate_video_filename(file.filename or "")
        temp_path = TEMP_DIR / f"video_{uuid.uuid4().hex}{suffix}"

        file_size = 0

        with temp_path.open("wb") as buffer:
            while True:
                chunk = file.file.read(1024 * 1024)

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > MAX_VIDEO_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds 50 MB.",
                    )

                buffer.write(chunk)

        metadata = video_metadata(temp_path)
        syncnet_evidence = None

        if suffix == ".mp4":
            try:
                report = analyze_mp4(temp_path)

            except ModuleNotFoundError as exc:
                raise HTTPException(
                    status_code=503,
                    detail="Detection model runtime is unavailable.",
                ) from exc

            except Exception as exc:
                from api.detection_engine.media_foundation import (
                    MediaFoundationDecodeError,
                    MediaFoundationResourceLimitError,
                    MissingAudioStreamError,
                    UnsupportedMediaCodecError,
                )

                if isinstance(exc, MediaFoundationResourceLimitError):
                    raise HTTPException(
                        status_code=413,
                        detail=str(exc),
                    ) from exc

                if isinstance(exc, MissingAudioStreamError):
                    raise HTTPException(
                        status_code=422,
                        detail="MP4 has no readable embedded audio stream.",
                    ) from exc

                if isinstance(exc, UnsupportedMediaCodecError):
                    raise HTTPException(
                        status_code=415,
                        detail=str(exc),
                    ) from exc

                if isinstance(exc, MediaFoundationDecodeError):
                    raise HTTPException(
                        status_code=400,
                        detail=f"MP4 could not be decoded: {exc}",
                    ) from exc

                if isinstance(exc, ValueError):
                    raise HTTPException(
                        status_code=422,
                        detail=str(exc),
                    ) from exc

                if isinstance(exc, FileNotFoundError):
                    raise HTTPException(
                        status_code=503,
                        detail=str(exc),
                    ) from exc

                logger.error(
                    "Detection Engine failed",
                    exc_info=True,
                )

                raise HTTPException(
                    status_code=503,
                    detail="Detection Engine runtime is unavailable.",
                ) from exc

            if report.sync.state.value == "unavailable":
                raise HTTPException(
                    status_code=503,
                    detail=report.sync.reason or "SyncNet is unavailable.",
                )

            if report.sync.state.value == "failed":
                raise HTTPException(
                    status_code=500,
                    detail="SyncNet inference failed; no result was produced.",
                )

            if report.sync.state.value == "skipped":
                raise HTTPException(
                    status_code=422,
                    detail=f"SyncNet analysis skipped: {report.sync.reason}",
                )

            if report.sync.result is None:
                raise HTTPException(
                    status_code=500,
                    detail="SyncNet returned no evidence.",
                )

            syncnet_evidence = SyncNetUploadEvidence(
                status=report.sync.state.value,
                offset_frames=report.sync.result.offset_frames,
                offset_ms=report.sync.result.offset_frames * 40,
                minimum_distance=report.sync.result.minimum_distance,
                distance_margin=report.sync.result.confidence,
                comparison_count=report.sync.result.comparison_count,
            )

        return VideoDetectionResponse(
            filename=file.filename,
            file_size_bytes=file_size,
            frame_count=metadata["frame_count"],
            status="success",
            message=(
                "Video uploaded and Detection Engine analysis completed."
                if syncnet_evidence is not None
                else "Video uploaded successfully; format-specific detection evidence is pending."
            ),
            video_info={
                "fps": metadata["fps"],
                "width": metadata["width"],
                "height": metadata["height"],
            },
            syncnet=syncnet_evidence,
        )

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    finally:
        if report is not None:
            close = getattr(report, "close", None)

            if callable(close):
                close()

        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass


# ---------------------------------------------------------
# VOICE DETECTION
# ---------------------------------------------------------

@app.post("/detect/voice", response_model=VoiceDetectionResponse)
def detect_voice(file: UploadFile = File(...)):
    """Analyze a bounded PCM WAV through the optional AASIST checkpoint."""

    temp_path = None

    try:
        suffix = Path(file.filename or "").suffix.lower()

        if suffix != ".wav":
            raise HTTPException(
                status_code=422,
                detail="Voice detection requires a PCM .wav file.",
            )

        temp_path = TEMP_DIR / f"voice_{uuid.uuid4().hex}.wav"

        file_size = 0

        with temp_path.open("wb") as buffer:
            while True:
                chunk = file.file.read(1024 * 1024)

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > MAX_VIDEO_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds 50 MB.",
                    )

                buffer.write(chunk)

        try:
            decoded, starts, scores, mean_score = analyze_voice_wav(temp_path)

        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=503,
                detail=str(exc),
            ) from exc

        except ModuleNotFoundError as exc:
            raise HTTPException(
                status_code=503,
                detail="PyTorch model runtime is unavailable.",
            ) from exc

        except RuntimeError as exc:
            raise HTTPException(
                status_code=503,
                detail=str(exc),
            ) from exc

        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            ) from exc

        segments = [
            VoiceDetectionSegmentEvidence(
                start_seconds=start,
                spoof_probability=score,
            )
            for start, score in zip(starts, scores)
        ]

        return VoiceDetectionResponse(
            filename=file.filename,
            file_size_bytes=file_size,
            status="success",
            message="WAV decoded and AASIST evidence generated.",
            sample_rate=decoded.sample_rate,
            duration_seconds=decoded.duration_seconds,
            mean_spoof_probability=mean_score,
            segments=segments,
        )

    except HTTPException:
        raise

    finally:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass


# ---------------------------------------------------------
# DETECTION SESSION
# ---------------------------------------------------------


logger = logging.getLogger(__name__)
LIVE_PROGRESS_LOCK = threading.Lock()
LIVE_PROGRESS: dict[str, dict] = {}
LIVE_PROGRESS_TTL_SECONDS = 900
MAX_LIVE_PROGRESS_ENTRIES = 512


def _prune_live_progress(now: float) -> None:
    expired = [
        analysis_id
        for analysis_id, entry in LIVE_PROGRESS.items()
        if entry["state"] != "processing"
        and now - entry["updated_at"] > LIVE_PROGRESS_TTL_SECONDS
    ]
    for analysis_id in expired:
        LIVE_PROGRESS.pop(analysis_id, None)


def _begin_live_progress(analysis_id: str) -> None:
    now = time.monotonic()
    with LIVE_PROGRESS_LOCK:
        _prune_live_progress(now)
        if analysis_id in LIVE_PROGRESS:
            raise HTTPException(status_code=409, detail="This analysis request has already been submitted.")
        if len(LIVE_PROGRESS) >= MAX_LIVE_PROGRESS_ENTRIES:
            terminal = sorted(
                (
                    (entry["updated_at"], key)
                    for key, entry in LIVE_PROGRESS.items()
                    if entry["state"] != "processing"
                )
            )
            for _, key in terminal[:len(LIVE_PROGRESS) - MAX_LIVE_PROGRESS_ENTRIES + 1]:
                LIVE_PROGRESS.pop(key, None)
            if len(LIVE_PROGRESS) >= MAX_LIVE_PROGRESS_ENTRIES:
                raise HTTPException(status_code=503, detail="Live analysis capacity is temporarily full.")
        LIVE_PROGRESS[analysis_id] = {
            "state": "processing",
            "progress": 5,
            "message": "Preparing the received media",
            "updated_at": now,
        }


def _update_live_progress(
    analysis_id: str,
    progress: int,
    message: str,
    state: str = "processing",
) -> None:
    with LIVE_PROGRESS_LOCK:
        entry = LIVE_PROGRESS.get(analysis_id)
        if entry is None:
            return
        entry.update(
            state=state,
            progress=(
                max(entry["progress"], progress)
                if state == "processing"
                else entry["progress"] if progress < 0 else progress
            ),
            message=message,
            updated_at=time.monotonic(),
        )



def _live_component_status(component, has_result: bool) -> str:
    state = component.state.value
    if state == "available" and not has_result:
        return "failed"
    return state


def _live_component_reason(name: str, state: str, reason: Optional[str]) -> Optional[str]:
    if state == "available":
        return None

    detail = (reason or "").lower()
    if "timed out" in detail or "timeout" in detail:
        return f"{name.capitalize()} analysis timed out before returning results."
    if name == "lip synchronization":
        if "shared face landmarks" in detail or "landmark inference unavailable" in detail:
            return "Facial landmark tracking was unavailable for a continuous lip-sync assessment."
        if "at least seven consecutive" in detail or "continuous face track" in detail:
            return "Not enough consecutive frames with one visible face to assess lip synchronization."
        if "audio does not cover" in detail or "audio is too short" in detail:
            return "The synchronized audio did not cover enough of the detected face sequence."
        if "aligned" in detail or "timestamps" in detail:
            return "The audio/video timing could not be aligned for this window."
        if state == "unavailable":
            return "The local lip-synchronization component is unavailable."
        if state == "failed":
            return "Lip-synchronization analysis encountered an error."
        return "The lip-sync prerequisites were not met for this window."
    if name == "video":
        if "landmark" in detail or "face" in detail or "crop" in detail:
            return "No usable face was available in enough frames for video scoring."
        if state == "unavailable":
            return "The local video-analysis component is unavailable."
        if state == "failed":
            return "Video analysis encountered an error."
        return "Video analysis could not be completed for this window."
    if state == "unavailable":
        return "The local sound-analysis component is unavailable."
    if state == "failed":
        return "Sound analysis encountered an error."
    return "Sound analysis could not be completed for this window."


def _build_live_window_verdict(
    session_id: str,
    assessment_status: str,
    video_score: Optional[float],
    sound_score: Optional[float],
    lip_sync_offset_ms: Optional[int],
    lip_sync_distance: Optional[float],
    module_reasons: list[str],
) -> dict:
    if assessment_status == "complete" and video_score is not None and sound_score is not None:
        fused = fuse_scores(
            [
                {"module": "live.video", "score": video_score, "confidence": 1.0, "signals": []},
                {"module": "live.sound", "score": sound_score, "confidence": 1.0, "signals": []},
            ]
        )
        status = fused["verdict"].upper()
        outcome = {
            "VERIFY": "Combined video and sound scores are in the verified range.",
            "REVIEW": "Combined video and sound scores are in the review range.",
            "REJECT": "Combined video and sound scores are in the high-risk range.",
        }[status]
        reasons = [
            outcome,
            "The existing configured score thresholds are used; lip-sync timing evidence is shown separately because it has no configured percentage threshold.",
        ]
        if lip_sync_offset_ms is not None and lip_sync_distance is not None:
            reasons.append(
                f"Lip-sync timing evidence: estimated offset {lip_sync_offset_ms} ms; minimum feature distance {lip_sync_distance:.3f}."
            )
    else:
        fused = fuse_scores([])
        status = "REVIEW"
        reasons = [
            "Assessment incomplete — review required. Missing module evidence is not treated as a clean result."
        ]
        reasons.extend(module_reasons)

    signed = _build_signed_verdict(
        session_id=session_id,
        status=status,
        risk_score=fused["risk"],
        reasons=reasons,
        method="live_call",
        scenario=SESSION_SCENARIOS.get(session_id, "finance"),
        demo_mode=False,
    )
    update_session_status(session_id, "completed")
    return signed


def _log_live_component(name: str, component, state: str) -> None:
    if state == "available":
        logger.info("Live %s analysis completed.", name)
        return
    logger.warning(
        "Live %s analysis %s; detail: %s",
        name,
        state,
        component.reason or "No result was returned.",
    )


@app.post("/detect/live-window", response_model=LiveWindowDetectionResponse)
def detect_live_window(
    file: UploadFile = File(...),
    session_id: str = Form(...),
    window_index: int = Form(...),
    analysis_id: Optional[str] = Form(default=None),
):
    """Analyze one browser-recorded, synchronized audio/video window."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".mp4", ".webm", ".mov"}:
        raise HTTPException(status_code=415, detail="Live windows must be MP4, WebM, or MOV recordings.")
    if not session_id.strip() or window_index < 1:
        raise HTTPException(status_code=422, detail="A session ID and positive window index are required.")
    if analysis_id:
        try:
            analysis_id = uuid.UUID(analysis_id).hex
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="A valid analysis request ID is required.") from exc
    else:
        analysis_id = uuid.uuid4().hex
    _begin_live_progress(analysis_id)

    source_path = TEMP_DIR / f"live_{uuid.uuid4().hex}{suffix}"
    normalized_path = source_path.with_suffix(".normalized.mp4")
    file_size = 0
    report = None
    slot_acquired = False
    try:
        try:
            acquire_analysis_slot()
            slot_acquired = True
        except DetectionAnalysisBusyError as exc:
            raise HTTPException(
                status_code=429,
                detail="Another live analysis is still running. Wait for it to finish before retrying.",
            ) from exc

        with source_path.open("wb") as buffer:
            while True:
                chunk = file.file.read(1024 * 1024)
                if not chunk:
                    break
                file_size += len(chunk)
                if file_size > MAX_VIDEO_SIZE:
                    raise HTTPException(status_code=413, detail="Live media window exceeds 50 MB.")
                buffer.write(chunk)
        _update_live_progress(analysis_id, 15, "Media received")

        try:
            normalize_live_window(source_path, normalized_path)
            _update_live_progress(analysis_id, 25, "Media prepared for analysis")
            report = analyze_mp4(
                normalized_path,
                progress_callback=lambda progress, message: _update_live_progress(
                    analysis_id, progress, message
                ),
                analysis_slot_acquired=True,
            )
        except DetectionAnalysisBusyError as exc:
            raise HTTPException(
                status_code=429,
                detail="Another live analysis is still running. Wait for it to finish before retrying.",
            ) from exc
        except ModuleNotFoundError as exc:
            raise HTTPException(status_code=503, detail="Detection model runtime is unavailable.") from exc
        except MediaFoundationDecodeError as exc:
            logger.info("Could not decode live media: %s", exc)
            raise HTTPException(
                status_code=422,
                detail="Could not process this live audio/video window. Check that it contains supported audio and video.",
            ) from exc
        except ValueError as exc:
            logger.info("Live media processing rejected: %s", exc)
            raise HTTPException(
                status_code=422,
                detail="Could not process this live audio/video window. Check that it contains supported audio and video.",
            ) from exc
        except FileNotFoundError as exc:
            logger.exception("A required live analysis resource is missing")
            raise HTTPException(
                status_code=503,
                detail="A required local analysis resource is unavailable. Check server setup and retry.",
            ) from exc
        except RuntimeError as exc:
            logger.exception("Live analysis runtime failed")
            raise HTTPException(
                status_code=503,
                detail="Live analysis could not start because a required service is unavailable.",
            ) from exc

        video_result = report.video.result
        audio_result = report.audio
        sync_result = report.sync.result
        video_status = _live_component_status(report.video, video_result is not None)
        sound_status = _live_component_status(
            report.audio, audio_result.mean_spoof_probability is not None
        )
        lip_sync_status = _live_component_status(report.sync, sync_result is not None)
        component_statuses = {
            "video": video_status,
            "sound": sound_status,
            "lip synchronization": lip_sync_status,
        }
        for component_name, component, component_status in (
            ("video", report.video, video_status),
            ("sound", report.audio, sound_status),
            ("lip synchronization", report.sync, lip_sync_status),
        ):
            _log_live_component(component_name, component, component_status)
        available_modules = sum(
            status == "available" for status in component_statuses.values()
        )
        assessment_status = (
            "complete" if available_modules == 3 else "partial" if available_modules else "unavailable"
        )
        if assessment_status == "complete":
            message = "All three assessments completed and the configured live verdict was issued."
        elif assessment_status == "partial":
            message = "Partial assessment — review required. One or more assessments could not be completed."
        else:
            message = "No assessment evidence was available — review required."

        video_reason = _live_component_reason(
            "video",
            video_status,
            report.faces.reason
            if report.faces.state.value != "available"
            else report.video.reason,
        )
        sound_reason = _live_component_reason(
            "sound", sound_status, audio_result.reason
        )
        lip_sync_reason = _live_component_reason(
            "lip synchronization", lip_sync_status, report.sync.reason
        )
        module_reasons = [
            f"{label}: {reason}"
            for label, state, reason in (
                ("Video Score unavailable", video_status, video_reason),
                ("Sound Score unavailable", sound_status, sound_reason),
                ("Lip Sync Assessment unavailable", lip_sync_status, lip_sync_reason),
            )
            if state != "available" and reason
        ]
        signed_verdict = _build_live_window_verdict(
            session_id=session_id,
            assessment_status=assessment_status,
            video_score=video_result.video_fake_probability if video_status == "available" else None,
            sound_score=audio_result.mean_spoof_probability if sound_status == "available" else None,
            lip_sync_offset_ms=sync_result.offset_frames * 40 if lip_sync_status == "available" else None,
            lip_sync_distance=(
                sync_result.minimum_distance if lip_sync_status == "available" else None
            ),
            module_reasons=module_reasons,
        )

        metadata = report.sampled_video.metadata
        response = LiveWindowDetectionResponse(
            status="success" if assessment_status == "complete" else "partial",
            assessmentStatus=assessment_status,
            sessionId=session_id,
            windowIndex=window_index,
            analyzedAt=datetime.now(timezone.utc),
            durationSeconds=metadata.duration_seconds or 0.0,
            fps=metadata.fps or 0.0,
            frameCount=metadata.frame_count,
            faceCount=report.faces.detected_faces,
            audioSampleRate=audio_result.waveform_sample_rate or 0,
            videoStatus=video_status,
            videoReason=video_reason,
            xceptionFakeProbability=(
                video_result.video_fake_probability if video_status == "available" else None
            ),
            xceptionScoredFrames=(
                len(video_result.frame_fake_probabilities)
                if video_status == "available" else None
            ),
            xceptionFrameProbabilities=(
                list(video_result.frame_fake_probabilities)
                if video_status == "available" else []
            ),
            soundStatus=sound_status,
            soundReason=sound_reason,
            aasistMeanSpoofProbability=(
                audio_result.mean_spoof_probability if sound_status == "available" else None
            ),
            aasistSegmentStartSeconds=(
                list(audio_result.segment_start_seconds) if sound_status == "available" else []
            ),
            aasistSegmentSpoofProbabilities=(
                list(audio_result.segment_spoof_probabilities)
                if sound_status == "available" else []
            ),
            lipSyncStatus=lip_sync_status,
            lipSyncReason=lip_sync_reason,
            syncnetOffsetFrames=sync_result.offset_frames if lip_sync_status == "available" else None,
            syncnetOffsetMilliseconds=(
                sync_result.offset_frames * 40 if lip_sync_status == "available" else None
            ),
            syncnetMinimumDistance=(
                sync_result.minimum_distance if lip_sync_status == "available" else None
            ),
            syncnetConfidence=sync_result.confidence if lip_sync_status == "available" else None,
            syncnetComparisonCount=(
                sync_result.comparison_count if lip_sync_status == "available" else None
            ),
            signedVerdict=signed_verdict,
            message=message,
        )
        _update_live_progress(
            analysis_id,
            100,
            "Analysis processing complete" if assessment_status == "complete"
            else "Analysis processing complete — review required",
            state="completed",
        )
        return response
    except HTTPException as exc:
        detail = exc.detail if isinstance(exc.detail, str) else "Live analysis failed."
        _update_live_progress(analysis_id, -1, detail, state="failed")
        raise
    except Exception:
        _update_live_progress(
            analysis_id, -1, "Live analysis failed. Retry the live check.", state="failed"
        )
        raise
    finally:
        try:
            try:
                if report is not None:
                    report.close()
            finally:
                for path in (source_path, normalized_path):
                    try:
                        path.unlink(missing_ok=True)
                    except OSError:
                        logger.exception("Could not remove temporary live media file")
        finally:
            if slot_acquired:
                release_analysis_slot()


@app.get("/detect/live-window/{analysis_id}/progress")
def get_live_window_progress(analysis_id: str):
    try:
        key = uuid.UUID(analysis_id).hex
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Live analysis progress was not found.") from exc
    with LIVE_PROGRESS_LOCK:
        _prune_live_progress(time.monotonic())
        entry = LIVE_PROGRESS.get(key)
        if entry is None:
            raise HTTPException(status_code=404, detail="Live analysis progress was not found.")
        return {
            "analysisId": key,
            "state": entry["state"],
            "progress": entry["progress"],
            "message": entry["message"],
        }



@app.post("/detect/{session_id}")
def detect_chunk(session_id: str, payload: DetectRequest):
    scenario = payload.scenario or SESSION_SCENARIOS.get(
        session_id,
        "finance",
    )

    SESSION_SCENARIOS[session_id] = scenario

    progress = min(payload.step * 25, 100)
    completed = progress >= 100

    # Mock detector scores until the real endpoints are integrated.
    if scenario == "hiring":
        results = [
            {
                "module": "detection.video",
                "score": 0.55,
                "confidence": 0.78,
                "signals": [
                    {
                        "name": "proxy_interview_risk",
                        "value": 0.62,
                    }
                ],
            },
            {
                "module": "detection.voice",
                "score": 0.42,
                "confidence": 0.70,
                "signals": [
                    {
                        "name": "unnatural_pause_pattern",
                        "value": 0.55,
                    }
                ],
            },
        ]

        alert = {
            "signal": "proxy_interview_risk",
            "message": "Simulated face/voice inconsistency. Manual review required.",
            "severity": "warning",
        }

    elif scenario == "helpdesk":
        results = [
            {
                "module": "detection.video",
                "score": 0.86,
                "confidence": 0.88,
                "signals": [
                    {
                        "name": "lip_sync_mismatch",
                        "value": 0.91,
                    }
                ],
            },
            {
                "module": "detection.voice",
                "score": 0.79,
                "confidence": 0.82,
                "signals": [
                    {
                        "name": "synthetic_voice_artifact",
                        "value": 0.84,
                    }
                ],
            },
        ]

        alert = {
            "signal": "synthetic_voice_artifact",
            "message": "Synthetic voice pattern flagged — MFA reset held.",
            "severity": "critical",
        }

    else:
        results = [
            {
                "module": "detection.video",
                "score": 0.14,
                "confidence": 0.88,
                "signals": [],
            },
            {
                "module": "detection.voice",
                "score": 0.18,
                "confidence": 0.81,
                "signals": [],
            },
        ]

        alert = {
            "signal": "live_signal_ok",
            "message": "Natural lip-sync and audio cadence observed.",
            "severity": "info",
        }

    if scenario == "hiring":
        consent_valid = has_valid_consent(session_id)

        if not consent_valid:
            return {
                "sessionId": session_id,
                "status": "REVIEW",
                "progress": 0,
                "alert": {
                    "signal": "consent_required",
                    "message": "Consent required. Use manual verification.",
                    "severity": "warning",
                },
                "reasons": ["consent_required"],
                "timestamp": _now_iso(),
                "completed": False,
                "fallbackRequired": True,
                "demoMode": True,
            }

        results.append(
            verification_response(consent=True)
        )

        fused = fuse_hiring_results(
            results,
            liveness_passed=None,
            cross_round_required=False,
        )

    else:
        fused = fuse_scores(
            results,
            liveness_passed=True if scenario == "finance" else None,
        )

    status = fused["verdict"].upper()

    if completed:
        create_session(
            session_id,
            channel="video",
            status="completed",
        )

        for result in results:
            save_module_result(
                session_id,
                result["module"],
                result["score"],
                result["confidence"],
                result["signals"],
            )

        signed = _build_signed_verdict(
            session_id=session_id,
            status=status,
            risk_score=fused["risk"],
            reasons=fused["reasons"],
            method="live_call",
            scenario=scenario,
        )

        _add_log(
            session_id,
            alert["signal"],
            alert["message"],
            status,
            alert["severity"],
            "video",
        )

        return {
            "sessionId": session_id,
            "status": status,
            "progress": progress,
            "alert": alert,
            "reasons": fused["reasons"],
            "timestamp": _now_iso(),
            "completed": True,
            "signedVerdict": signed,
            "demoMode": scenario == "hiring" if demo_mode is None else demo_mode,
        }

    return {
        "sessionId": session_id,
        "status": status,
        "progress": progress,
        "alert": alert,
        "reasons": fused["reasons"],
        "timestamp": _now_iso(),
        "completed": False,
        "demoMode": scenario == "hiring" if demo_mode is None else demo_mode,
    }


# ---------------------------------------------------------
# LIVENESS CHALLENGE
# ---------------------------------------------------------

@app.get("/liveness/challenge")
def liveness_challenge(sessionId: str = Query(...)):
    # Backend consent check: do not issue a challenge without consent.
    if not has_valid_consent(sessionId):
        raise HTTPException(
            status_code=403,
            detail="Valid consent is required before starting liveness verification.",
        )

    now = datetime.now(timezone.utc)

    challenge_id = f"chl-{uuid.uuid4().hex[:8]}"
    expires_at = (now + timedelta(seconds=60)).isoformat()
    tasks = create_liveness_challenge()
    prompt = " and then ".join(
        task["instruction"] for task in tasks
    )

    ACTIVE_CHALLENGES[challenge_id] = {
        "sessionId": sessionId,
        "expiresAt": expires_at,
        "tasks": tasks,
    }

    return {
        "challengeId": challenge_id,
        "sessionId": sessionId,
        "prompt": prompt,
        "instruction": "Complete both challenges in order while staying inside the frame.",
        "tasks": tasks,
        "durationSeconds": 60,
        "issuedAt": now.isoformat(),
        "expiresAt": expires_at,
        "demoMode": False,
    }


@app.post("/liveness/{challenge_id}/verify")
async def liveness_verify(
    challenge_id: str,
    video: UploadFile | None = File(default=None),
    timings: str | None = Form(default=None),
):
    challenge = ACTIVE_CHALLENGES.pop(challenge_id, None)

    # Reject unknown challenges.
    if not challenge:
        raise HTTPException(
            status_code=404,
            detail="Unknown or expired liveness challenge.",
        )

    session_id = challenge.get("sessionId")

    # Check that consent is still valid before processing any video.
    if not session_id or not has_valid_consent(session_id):
        ACTIVE_CHALLENGES.pop(challenge_id, None)

        raise HTTPException(
            status_code=403,
            detail="Valid consent is required for liveness verification.",
        )

    now = datetime.now(timezone.utc)

    # Reject and remove expired challenges.
    expires_at = datetime.fromisoformat(
        challenge["expiresAt"]
    )

    if expires_at < now:
        ACTIVE_CHALLENGES.pop(challenge_id, None)

        return {
            "challengeId": challenge_id,
            "passed": False,
            "status": "REJECT",
            "message": "Challenge expired before response arrived.",
            "reasons": ["liveness_challenge_expired"],
            "checkedAt": now.isoformat(),
            "demoMode": False,
        }

    if video is None:
        ACTIVE_CHALLENGES.pop(challenge_id, None)

        return {
            "challengeId": challenge_id,
            "passed": False,
            "status": "REJECT",
            "message": "No liveness video was uploaded.",
            "reasons": ["liveness_video_missing"],
            "checkedAt": now.isoformat(),
            "demoMode": False,
        }

    try:
        # Read the upload in bounded chunks.
        video_bytes = await _read_upload_limited(video)

        tasks = [
            dict(task)
            for task in challenge["tasks"]
        ]

        if timings:
            try:
                parsed = json.loads(timings)

                for idx in range(min(2, len(tasks), len(parsed))):
                    tasks[idx]["start_time"] = float(
                        parsed[idx]["start_time"]
                    )

                    tasks[idx]["end_time"] = float(
                        parsed[idx]["end_time"]
                    )

            except Exception:
                return {
                    "challengeId": challenge_id,
                    "passed": False,
                    "status": "REJECT",
                    "message": "Invalid challenge timing data.",
                    "reasons": ["liveness_invalid_timings"],
                    "checkedAt": _now_iso(),
                    "demoMode": False,
                }

        # Check consent again immediately before processing.
        if not has_valid_consent(session_id):
            raise HTTPException(
                status_code=403,
                detail="Consent is no longer valid."
            )
        passed = verify_liveness(
            video_bytes,
            tasks,
        )

        status = "VERIFY" if passed else "REJECT"
        reasons = [] if passed else ["liveness_challenge_failed"]

        signed = _build_signed_verdict(
            session_id=session_id,
            status=status,
            risk_score=0.05 if passed else 0.9,
            reasons=reasons,
            method="liveness_check",
        )

        return {
            "challengeId": challenge_id,
            "passed": bool(passed),
            "status": status,
            "message": (
                "Active liveness challenge completed within window."
                if passed
                else "Liveness challenge verification failed."
            ),
            "reasons": reasons,
            "checkedAt": _now_iso(),
            "signedVerdict": signed,
            "demoMode": False,
        }

    finally:
        # A challenge can only be used once.
        ACTIVE_CHALLENGES.pop(challenge_id, None)

        # Close the uploaded file after processing.
        await video.close()


# ---------------------------------------------------------
# NON-BIOMETRIC FALLBACK
# ---------------------------------------------------------

@app.post("/fallback/init")
def fallback_init(payload: FallbackInitRequest):
    fallback_id = f"fbk-{uuid.uuid4().hex[:8]}"
    code = "482910"

    ACTIVE_FALLBACKS[fallback_id] = {
        "sessionId": payload.sessionId,
        "code": code,
    }

    return {
        "fallbackId": fallback_id,
        "sessionId": payload.sessionId,
        "methodName": "One-Time Verification Code",
        "instructions": "Enter the 6-digit verification code sent to your trusted device (no biometrics used).",
        "destinationHint": "•••• ••89 (trusted contact)",
        "expiresInSeconds": 300,
        "demoMode": False,
    }


@app.post("/fallback/verify")
def fallback_verify(payload: FallbackVerifyRequest):
    record = ACTIVE_FALLBACKS.get(payload.fallbackId)

    expected = (
        record["code"]
        if record and record["sessionId"] == payload.sessionId
        else None
    )

    verified = (
        record is not None
        and record["sessionId"] == payload.sessionId
        and payload.code.strip() == expected
    )

    status = "VERIFY" if verified else "REVIEW"

    reasons = (
        []
        if verified
        else ["invalid_fallback_code"]
    )

    signed = None

    if verified:
        create_session(
            payload.sessionId,
            channel="voice",
            status="fallback_completed",
        )

        signed = _build_signed_verdict(
            session_id=payload.sessionId,
            status="VERIFY",
            risk_score=0.10,
            reasons=["non_biometric_fallback_verified"],
            method="non_biometric_code",
        )

        ACTIVE_FALLBACKS.pop(
            payload.fallbackId,
            None,
        )

    return {
        "fallbackId": payload.fallbackId,
        "sessionId": payload.sessionId,
        "status": status,
        "verified": verified,
        "message": (
            "Verified via non-biometric fallback."
            if verified
            else "Code did not match — please retry."
        ),
        "reasons": reasons,
        "signedVerdict": signed,
        "demoMode": False,
    }


# ---------------------------------------------------------
# MESSAGE CHECK
# ---------------------------------------------------------

@app.post("/check/message")
def check_message(payload: MessageCheckRequest):
    check_id = f"msg-{uuid.uuid4().hex[:8]}"
    session_id = f"sess-{uuid.uuid4().hex[:8]}"

    try:
        mc = run_message_check(url_field=payload.url, text=payload.text)
    except InvalidUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    signals = []
    for sig in mc.get("signals", []):
        val = sig.get("value", 0.0)
        sev = "critical" if val >= 0.7 else ("warning" if val >= 0.4 else "info")
        signals.append(
            {
                "name": sig.get("name", "message_signal"),
                "detail": sig.get("detail") or mc.get("warning") or mc.get("headline") or "",
                "severity": sev,
            }
        )

    if not signals:
        signals.append(
            {
                "name": "link_check_ok",
                "detail": mc.get("headline") or "No suspicious patterns detected in submitted content.",
                "severity": "info",
            }
        )

    fused = fuse_scores(
        [
            {
                "module": mc.get("module", "messages.check"),
                "score": float(mc.get("score", 0.0)),
                "confidence": float(mc.get("confidence", 0.0)),
                "signals": mc.get("signals", []),
            }
        ]
    )

    if mc.get("reasons"):
        for r in mc["reasons"]:
            if r not in fused["reasons"]:
                fused["reasons"].append(r)

    status = fused["verdict"].upper()

    create_session(
        session_id,
        channel="message",
        status="completed",
    )

    save_module_result(
        session_id,
        mc.get("module", "messages.check"),
        float(mc.get("score", 0.0)),
        float(mc.get("confidence", 0.0)),
        mc.get("signals", []),
    )

    signed = _build_signed_verdict(
        session_id=session_id,
        status=status,
        risk_score=fused["risk"],
        reasons=fused["reasons"],
        method="message_check",
    )

    headline = (
        "High-risk suspicious message detected"
        if status == "REJECT"
        else "Review recommended before clicking"
        if status == "REVIEW"
        else "No known warning signs found."
    )

    _add_log(
        session_id,
        signals[0]["name"],
        headline,
        status,
        signals[0]["severity"],
        "message",
    )

    return {
        "checkId": check_id,
        "status": status,
        "riskLevel": _risk_level(status),
        "headline": headline,
        "reasons": fused["reasons"],
        "signals": signals,
        "checkedAt": _now_iso(),
        "signedVerdict": signed,
        "demoMode": False,
    }


@app.post("/check/image")
async def check_image_endpoint(file: UploadFile = File(...)):
    check_id = f"img-{uuid.uuid4().hex[:8]}"
    session_id = f"sess-{uuid.uuid4().hex[:8]}"
    image_bytes: bytes | None = None
    try:
        try:
            image_bytes = await read_upload_bounded(file, max_bytes=DEFAULT_MAX_UPLOAD_BYTES)
            result = await run_in_threadpool(
                image_checker.check_image,
                image_bytes,
                filename=None,
                content_type=file.content_type,
            )
        except Exception as exc:
            status_code, detail = map_image_error(exc)
            raise HTTPException(status_code=status_code, detail=detail)
        finally:
            image_bytes = None
            await file.close()

        module_result = result["module_result"]
        fused = fuse_scores([module_result])
        status, safeguard_reasons = apply_review_safeguard(
            status=fused["verdict"].upper(),
            detectors=result.get("detectors") or (),
            signals_detailed=result.get("signals_detailed") or (),
        )
        merged_reasons = merge_reasons(
            fused.get("reasons") or (),
            result.get("reasons") or (),
            safeguard_reasons,
        )

        create_session(session_id, channel="image", status="completed")
        save_module_result(
            session_id,
            module_result["module"],
            module_result["score"],
            module_result["confidence"],
            module_result["signals"],
        )
        signed = _build_signed_verdict(
            session_id=session_id,
            status=status,
            risk_score=fused["risk"],
            reasons=merged_reasons,
            method="image_check",
        )
        response = build_image_response(
            check_id=check_id,
            status=status,
            service_result=result,
            checked_at=_now_iso(),
            fused_reasons=fused.get("reasons") or (),
            extra_reasons=safeguard_reasons,
            signed_verdict=signed,
            risk_level=_risk_level(status),
        )
        first_signal = response["signals"][0] if response["signals"] else {"name": "image_check", "severity": "info"}
        _add_log(session_id, first_signal["name"], response["headline"], status, first_signal["severity"], "image")
        return response
    except HTTPException:
        raise
    except Exception as exc:
        status_code, detail = map_image_error(exc)
        raise HTTPException(status_code=status_code, detail=detail)


# ---------------------------------------------------------
# VERDICT VERIFICATION
# ---------------------------------------------------------

@app.post("/verdict/verify")
def check_verdict(req: VerdictVerifyRequest):
    checked_at = _now_iso()

    result = verify_verdict(
        req.token.strip()
    )

    if not result["valid"]:
        outcome = (
            "EXPIRED"
            if result.get("error") == "expired"
            else "INVALID_SIGNATURE"
        )

        msg = (
            "This verdict token has expired."
            if outcome == "EXPIRED"
            else "Signature check failed — token is invalid or tampered with."
        )

        return {
            "outcome": outcome,
            "message": msg,
            "checkedAt": checked_at,
            "demoMode": False,
        }

    payload = result["payload"]

    session_id = (
        payload.get("sessionId")
        or payload.get("session_id", "")
    )

    if payload.get("scenario") == "hiring":
        from contextlib import closing
        import sqlite3

        try:
            with closing(_connect()) as conn:
                row = conn.execute(
                    """
                    SELECT signature, revoked
                    FROM verdicts
                    WHERE session_id = ?
                    """,
                    (session_id,),
                ).fetchone()

            active = (
                row is not None
                and row[0] == req.token.strip()
                and row[1] == 0
                and has_valid_consent(session_id)
            )

        except sqlite3.Error:
            active = False

        if not active:
            return {
                "outcome": "INVALID_SIGNATURE",
                "message": "Hiring verdict is no longer active or consent is unavailable.",
                "checkedAt": checked_at,
                "demoMode": True,
            }

    if is_verdict_revoked(session_id):
        return {
            "outcome": "INVALID_SIGNATURE",
            "message": "This verdict has been revoked and is no longer trusted.",
            "checkedAt": checked_at,
            "demoMode": False,
        }

    return {
        "outcome": "VALID",
        "message": "Ed25519 signature verified — verdict is authentic and untampered.",
        "verdict": {
            "verdictId": payload.get(
                "verdictId",
                f"vrd-{session_id}",
            ),
            "sessionId": session_id,
            "status": payload.get(
                "status",
                payload.get("verdict", "REVIEW").upper(),
            ),
            "riskLevel": payload.get(
                "riskLevel",
                _risk_level(payload.get("status", "REVIEW")),
            ),
            "reasons": payload.get("reasons", []),
            "issuedAt": payload.get("issuedAt", checked_at),
            "expiresAt": payload.get("expiresAt", checked_at),
            "method": payload.get("method", "live_call"),
            "issuer": payload.get("issuer", ISSUER),
        },
        "checkedAt": checked_at,
        "demoMode": payload.get(
            "demoMode",
            payload.get("scenario") == "hiring",
        ),
    }


# ---------------------------------------------------------
# ADMIN VERDICT LIST
# ---------------------------------------------------------

@app.get("/verdict")
def list_admin_sessions():
    sessions_out = []

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT
                v.session_id,
                s.created_at,
                v.issued_at,
                v.verdict,
                v.risk,
                v.reasons,
                s.status,
                s.channel,
                v.signature
            FROM verdicts v
            LEFT JOIN sessions s
                ON s.session_id = v.session_id
            ORDER BY v.issued_at DESC
            LIMIT 50
            """
        ).fetchall()

    for (
        sid,
        created_at,
        issued_at,
        verdict,
        risk,
        reasons_json,
        session_status,
        channel,
        signature,
    ) in rows:

        status_upper = (
            verdict or "review"
        ).upper()

        sessions_out.append(
            {
                "sessionId": sid,
                "createdAt": created_at or issued_at,
                "updatedAt": issued_at,
                "verdict": status_upper,
                "riskLevel": _risk_level(status_upper),
                "reasons": json.loads(reasons_json or "[]"),
                "status": session_status or "completed",
                "method": (
                    "message_check"
                    if channel == "message"
                    else "image_check"
                    if channel == "image"
                    else "live_call"
                ),
                "scenario": SESSION_SCENARIOS.get(
                    sid,
                    "finance",
                ),
                "durationSeconds": 12,
                "verdictId": f"vrd-{sid[:8]}",
                "signedToken": signature,
                "participantLabel": f"Session {sid[-4:]}",
                "channelLabel": (
                    channel or "video"
                ).capitalize(),
                "demoMode": False,
            }
        )

    return {
        "sessions": sessions_out,
        "recentLogs": RECENT_LOGS,
        "fetchedAt": _now_iso(),
        "demoMode": False,
    }


@app.post("/verdict/revoke")
def revoke(session_id: str):
    revoke_verdict(session_id)

    return {
        "session_id": session_id,
        "revoked": True,
    }


# ---------------------------------------------------------
# DATA RETENTION CLEANUP
# ---------------------------------------------------------

@app.post("/admin/cleanup")
def run_cleanup(retention_days: int = 30):
    deleted = cleanup_expired_records(
        retention_days=retention_days,
    )

    return {
        "deleted_sessions": deleted,
        "retention_days": retention_days,
    }


# ---------------------------------------------------------
# WEBSOCKET
# ---------------------------------------------------------

@app.websocket("/ws/verify")
async def live_updates(
    websocket: WebSocket,
    sessionId: str = Query("a1b2c3"),
):
    await websocket.accept()

    try:
        await websocket.send_json(
            {
                "type": "status_update",
                "sessionId": sessionId,
                "timestamp": _now_iso(),
                "status": "REVIEW",
                "progress": 25,
                "message": "Connected to Core API live stream.",
                "severity": "info",
            }
        )

        await asyncio.sleep(1.0)

        await websocket.send_json(
            {
                "type": "progress",
                "sessionId": sessionId,
                "timestamp": _now_iso(),
                "progress": 60,
                "message": "Scanning live audio and video frames in memory.",
                "severity": "info",
            }
        )

        while True:
            await asyncio.sleep(15)

            await websocket.send_json(
                {
                    "type": "heartbeat",
                    "sessionId": sessionId,
                    "timestamp": _now_iso(),
                }
            )

    except WebSocketDisconnect:
        pass