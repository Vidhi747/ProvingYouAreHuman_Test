"""Service orchestration for image checking.

This module coordinates validation, signals, model adapters, and scoring.
It does not issue a final platform verdict; the core API does that.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from api.image_checker.models.base import DetectorRegistry
from api.image_checker.models.community_forensics_adapter import CommunityForensicsAdapter
from api.image_checker.models.universal_fake_detect import UniversalFakeDetectAdapter
from api.image_checker.schemas import EnsembleResult, ImageCheckError, SignalResult
from api.image_checker.scoring import aggregate_results
from api.image_checker.signals.c2pa_signal import C2PASignal
from api.image_checker.signals.ela_signal import ElaSignal
from api.image_checker.signals.fft_signal import FftSignal
from api.image_checker.signals.metadata_signal import MetadataSignal
from api.image_checker.utils.image_io import decode_image_bytes
from api.image_checker.version import VERSION
from api.schemas import ModuleResponse

CONFIG_PATH = Path(__file__).parent / "config" / "image_check.json"


def _load_config(config_path: str | None = None) -> dict[str, Any]:
    path = Path(config_path) if config_path else CONFIG_PATH
    with open(path, "r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def _build_detectors(config: dict[str, Any]) -> DetectorRegistry:
    models_cfg = config.get("models", {})
    ufd_cfg = models_cfg.get("universal_fake_detect", {})
    cf_cfg = models_cfg.get("community_forensics", {})
    detectors = [
        UniversalFakeDetectAdapter(
            enabled=bool(ufd_cfg.get("enabled", False)),
            arch=str(ufd_cfg.get("arch", "CLIP:ViT-L/14")),
            backbone_weights_path=str(ufd_cfg.get("backbone_weights_path", "")),
            fc_weights_path=str(ufd_cfg.get("fc_weights_path", "")),
            device=str(ufd_cfg.get("device", "cpu")),
            lazy_load=bool(ufd_cfg.get("lazy_load", True)),
        ),
        CommunityForensicsAdapter(enabled=bool(cf_cfg.get("enabled", False))),
    ]
    return DetectorRegistry(detectors=detectors)


def _build_signals() -> list[Any]:
    # Order is deterministic for stable responses/tests.
    return [MetadataSignal(), C2PASignal(), ElaSignal(), FftSignal()]


def _normalize_module_response(ensemble: EnsembleResult, *, config: dict[str, Any], latency_ms: int) -> dict[str, Any]:
    module = str(config.get("module", "detection.image"))
    response = ModuleResponse(
        module=module,
        score=ensemble.score,
        confidence=ensemble.confidence,
        signals=[signal.to_api_signal() for signal in ensemble.signals],
        latency_ms=latency_ms,
        version=str(config.get("version", VERSION)),
    )
    payload = response.model_dump()
    payload["_reasons"] = ensemble.reasons
    payload["_summary"] = ensemble.summary
    return payload


def check_image(
    image_bytes: bytes,
    *,
    filename: str | None = None,
    content_type: str | None = None,
    config_path: str | None = None,
) -> dict[str, Any]:
    """Run the image-checking pipeline.

    Validates/decodes the image once, runs available signals/detectors, and
    aggregates results. This function does not issue a final platform verdict.
    """
    started = time.perf_counter()
    config = _load_config(config_path)

    if not image_bytes:
        raise ImageCheckError("Uploaded image is empty.")

    max_bytes = int(config.get("max_upload_bytes", 10 * 1024 * 1024))
    allowed_mime_types = [str(m).lower() for m in config.get("allowed_mime_types", [])]
    max_pixels = int(config.get("max_pixels", 25_000_000))

    decoded = decode_image_bytes(
        image_bytes,
        filename=filename,
        content_type=content_type,
        max_upload_bytes=max_bytes,
        allowed_mime_types=allowed_mime_types,
        max_pixels=max_pixels,
    )

    signal_results: list[SignalResult] = []
    for signal in _build_signals():
        try:
            if signal.name == "c2pa_provenance":
                result = signal.evaluate(image_bytes, content_type=decoded.mime_type or content_type)
            elif signal.name == "metadata_inconsistency":
                result = signal.evaluate(decoded, metadata={"exif": decoded.exif, **decoded.metadata})
            else:
                result = signal.evaluate(decoded)
            signal_results.append(result)
        except Exception as exc:  # noqa: BLE001 - isolated signal failure
            signal_results.append(
                SignalResult(
                    name=getattr(signal, "name", "unknown_signal"),
                    value=0.0,
                    status="unavailable",
                    reason="Signal evaluation failed.",
                    detail=f"{type(exc).__name__}: {exc}",
                    severity="info",
                    evidence={},
                )
            )

    detector_registry = _build_detectors(config)
    detector_outputs = detector_registry.run_all(image=decoded.image)

    ensemble = aggregate_results(
        signal_results=signal_results,
        detector_outputs=detector_outputs,
        config=config,
    )
    latency_ms = int((time.perf_counter() - started) * 1000)
    payload = _normalize_module_response(ensemble, config=config, latency_ms=latency_ms)

    return {
        "module_result": {k: v for k, v in payload.items() if not k.startswith("_")},
        "reasons": payload["_reasons"],
        "summary": payload["_summary"],
        "signals_detailed": [signal.__dict__ for signal in signal_results],
        "detectors": [output.model_dump() for output in detector_outputs],
        "image": {
            "format": decoded.format,
            "mime_type": decoded.mime_type,
            "width": decoded.width,
            "height": decoded.height,
            "size_bytes": decoded.size_bytes,
        },
    }
