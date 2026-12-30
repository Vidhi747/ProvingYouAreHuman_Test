"""Endpoint helper utilities for the image-checking module (Stage 7.1).

These helpers live inside api/image_checker/ and reuse existing module
contracts (ImageCheckError and service.check_image output shape). They do
not register FastAPI routes, do not modify api/fusion.py, do not sign
verdicts, and never write uploaded image bytes to disk.
"""

from __future__ import annotations

import inspect
import re
from collections.abc import Iterable
from typing import Any

from api.image_checker.schemas import ImageCheckError

DEFAULT_MAX_UPLOAD_BYTES = 10 * 1024 * 1024
DEFAULT_CHUNK_SIZE = 64 * 1024

_SAFE_IMAGE_KEYS = ("format", "mime_type", "width", "height", "size_bytes")
_PATH_PATTERN = re.compile(r"(?:[A-Za-z]:\\[^\s'\"]+|/(?:[\w.\-]+/)+[\w.\-]+)")


def _sanitize_text(value: Any, *, max_len: int = 240) -> str:
    """Return a bounded string with filesystem paths redacted."""
    text = str(value or "").strip()
    if not text:
        return ""
    text = _PATH_PATTERN.sub("<path>", text)
    if len(text) > max_len:
        return text[:max_len] + "..."
    return text


def _risk_level_for_status(status: str) -> str:
    upper = status.upper()
    if upper == "REJECT":
        return "HIGH"
    if upper == "REVIEW":
        return "MEDIUM"
    return "LOW"


def _clamp_unit(value: Any, default: float = 0.0) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, num))


async def _close_upload(upload_file: Any) -> None:
    close_fn = getattr(upload_file, "close", None)
    if not callable(close_fn):
        return
    result = close_fn()
    if inspect.isawaitable(result):
        await result


async def read_upload_bounded(
    upload_file: Any,
    max_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> bytes:
    """Read an uploaded image in memory up to `max_bytes` bytes.

    Reads in bounded chunks, stops once `max_bytes + 1` bytes are reached,
    rejects empty or oversized uploads with ImageCheckError, never persists
    uploaded bytes, and always closes the upload resource in a finally block.
    """
    if max_bytes <= 0:
        raise ValueError("max_bytes must be a positive integer.")
    if chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer.")

    buffer = bytearray()
    primary_error: BaseException | None = None
    try:
        read_fn = getattr(upload_file, "read", None)
        if not callable(read_fn):
            raise ImageCheckError("Uploaded image stream is invalid.")

        limit = max_bytes + 1
        while len(buffer) < limit:
            remaining = limit - len(buffer)
            read_size = min(chunk_size, remaining)
            chunk = read_fn(read_size)
            if inspect.isawaitable(chunk):
                chunk = await chunk
            if not chunk:
                break
            if not isinstance(chunk, (bytes, bytearray)):
                raise ImageCheckError("Uploaded image stream returned invalid data.")
            buffer.extend(chunk)
            if len(buffer) > max_bytes:
                buffer.clear()
                raise ImageCheckError(
                    f"Image exceeds maximum allowed size of {max_bytes} bytes."
                )

        if not buffer:
            raise ImageCheckError("Uploaded image is empty.")
        data = bytes(buffer)
        buffer.clear()
        return data
    except BaseException as exc:
        primary_error = exc
        buffer.clear()
        raise
    finally:
        try:
            await _close_upload(upload_file)
        except Exception:
            if primary_error is None:
                raise


def map_image_error(exc: Exception) -> tuple[int, str]:
    """Map image validation/processing exceptions to (HTTP status, safe message).

    Never returns raw exception text, filesystem paths, or stack traces.
    """
    if isinstance(exc, ImageCheckError):
        msg = str(exc).lower()
        if "exceeds maximum allowed size" in msg:
            return 413, "Uploaded image exceeds the maximum allowed size."
        if "dependency is unavailable" in msg or "pillow" in msg:
            return (
                503,
                "Image analysis service is temporarily unavailable because a required decoding dependency is missing.",
            )
        if "empty" in msg:
            return 422, "Uploaded image is empty."
        if "does not match detected image type" in msg:
            return 422, "Declared image content type does not match the detected image format."
        if "dimensions are too large" in msg or "too large to decode" in msg:
            return 422, "Image dimensions exceed safe processing limits."
        if "unsupported" in msg or "unrecognized" in msg:
            return 422, "Unsupported image format. Allowed formats: JPEG, PNG, WEBP."
        if (
            "corrupted" in msg
            or "not a valid" in msg
            or "could not be decoded" in msg
            or "invalid dimensions" in msg
            or "could not be processed" in msg
            or "stream" in msg
        ):
            return 422, "Uploaded image is corrupted or could not be decoded safely."
        return 422, "Uploaded image could not be validated safely."
    return 500, "Image analysis failed due to an internal error."


def merge_reasons(*reason_groups: Iterable[Any]) -> list[str]:
    """Merge and deduplicate reason codes while preserving order."""
    merged: list[str] = []
    seen: set[str] = set()
    for group in reason_groups:
        if not group:
            continue
        for item in group:
            if not isinstance(item, str):
                continue
            cleaned = _sanitize_text(item, max_len=120)
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                merged.append(cleaned)
    return merged


def _has_available_ai_model(detectors: Iterable[dict[str, Any]]) -> bool:
    return any(
        isinstance(d, dict) and bool(d.get("available")) and d.get("score") is not None
        for d in detectors
    )


def _has_verified_c2pa_provenance(signals_detailed: Iterable[dict[str, Any]]) -> bool:
    for signal in signals_detailed:
        if not isinstance(signal, dict):
            continue
        if signal.get("name") != "c2pa_provenance":
            continue
        if signal.get("status") != "ok":
            continue
        evidence = signal.get("evidence") or {}
        if isinstance(evidence, dict) and evidence.get("validation_state") == "verified":
            return True
    return False


def apply_review_safeguard(
    *,
    status: str,
    detectors: Iterable[dict[str, Any]] = (),
    signals_detailed: Iterable[dict[str, Any]] = (),
) -> tuple[str, list[str]]:
    """Explicit, opt-in REVIEW safeguard helper.

    Prevents emitting VERIFY when neither an AI detector is available nor
    cryptographically verified C2PA provenance exists. Does NOT modify
    api/fusion.py and is NOT called implicitly by build_image_response.
    """
    upper = str(status or "").strip().upper()
    if upper != "VERIFY":
        return upper, []
    if _has_available_ai_model(detectors) or _has_verified_c2pa_provenance(signals_detailed):
        return upper, []
    return "REVIEW", ["no_ai_detector_available"]


def _safe_signals(signals_detailed: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    safe_list: list[dict[str, Any]] = []
    for signal in signals_detailed:
        if not isinstance(signal, dict):
            continue
        # Deliberately omit `evidence` (may contain EXIF/GPS/metadata) and `detail`.
        safe_list.append(
            {
                "name": _sanitize_text(signal.get("name", "unknown_signal"), max_len=80),
                "value": _clamp_unit(signal.get("value", 0.0)),
                "status": _sanitize_text(signal.get("status", "unavailable"), max_len=32),
                "reason": _sanitize_text(signal.get("reason", ""), max_len=240),
                "severity": _sanitize_text(signal.get("severity", "info"), max_len=32),
            }
        )
    return safe_list


def _safe_detectors(detectors: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    safe_list: list[dict[str, Any]] = []
    for detector in detectors:
        if not isinstance(detector, dict):
            continue
        evidence = detector.get("evidence") or {}
        calibrated = evidence.get("calibrated") if isinstance(evidence, dict) else None
        raw_score = detector.get("score")
        raw_conf = detector.get("confidence")
        available = bool(detector.get("available"))
        safe_list.append(
            {
                "name": _sanitize_text(detector.get("name", "unknown_detector"), max_len=80),
                "available": available,
                "score": _clamp_unit(raw_score) if (available and raw_score is not None) else None,
                "confidence": _clamp_unit(raw_conf) if raw_conf is not None else None,
                "calibrated": bool(calibrated) if isinstance(calibrated, bool) else None,
            }
        )
    return safe_list


def _safe_image_summary(image_info: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(image_info, dict):
        return {}
    return {key: image_info[key] for key in _SAFE_IMAGE_KEYS if key in image_info}


def _default_headline(status_upper: str, *, ai_model_available: bool) -> str:
    if status_upper == "REJECT":
        return "High-risk image manipulation indicators detected."
    if status_upper == "REVIEW":
        if not ai_model_available:
            return "Review recommended; automated checks are heuristic-only or inconclusive."
        return "Review recommended before trusting this image."
    if not ai_model_available:
        return "No strong heuristic manipulation indicators found (no AI detector active)."
    return "No strong manipulation indicators found."


def build_image_response(
    *,
    check_id: str,
    status: str,
    service_result: dict[str, Any],
    checked_at: str,
    fused_reasons: Iterable[str] = (),
    extra_reasons: Iterable[str] = (),
    signed_verdict: dict[str, Any] | None = None,
    risk_level: str | None = None,
) -> dict[str, Any]:
    """Shape a flat, privacy-safe API response aligned with /check/message.

    Never exposes raw image bytes, base64 payloads, filenames, EXIF, GPS
    coordinates, or internal paths, and never fabricates AI detection results.
    """
    module_result = service_result.get("module_result") or {}
    detectors_raw = service_result.get("detectors") or []
    signals_raw = service_result.get("signals_detailed") or []

    status_upper = str(status or "").strip().upper()
    resolved_risk_level = risk_level or _risk_level_for_status(status_upper)

    safe_detectors = _safe_detectors(detectors_raw)
    ai_model_available = _has_available_ai_model(safe_detectors)
    merged_reasons = merge_reasons(
        fused_reasons,
        service_result.get("reasons") or (),
        extra_reasons,
    )

    return {
        "checkId": _sanitize_text(check_id, max_len=64),
        "status": status_upper,
        "riskLevel": resolved_risk_level,
        "headline": _default_headline(status_upper, ai_model_available=ai_model_available),
        "summary": _sanitize_text(service_result.get("summary", ""), max_len=240),
        "reasons": merged_reasons,
        "signals": _safe_signals(signals_raw),
        "detectors": safe_detectors,
        "aiModelAvailable": ai_model_available,
        "module": _sanitize_text(module_result.get("module", "detection.image"), max_len=64),
        "score": _clamp_unit(module_result.get("score", 0.5), default=0.5),
        "confidence": _clamp_unit(module_result.get("confidence", 0.0), default=0.0),
        "latency_ms": max(0, int(module_result.get("latency_ms", 0))),
        "version": _sanitize_text(module_result.get("version", ""), max_len=32),
        "image": _safe_image_summary(service_result.get("image")),
        "checkedAt": _sanitize_text(checked_at, max_len=64),
        "signedVerdict": signed_verdict,
        "demoMode": False,
    }
