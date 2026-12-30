"""Detector interfaces and registry for image AI-detection models."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from api.image_checker.schemas import DetectorOutput


class ImageDetector(Protocol):
    """Minimal interface for pluggable image detectors."""

    name: str

    def is_available(self) -> bool:
        """Return True when dependencies/weights/config are ready."""

    def predict(self, image: Any) -> DetectorOutput:
        """Run inference on a decoded RGB image object."""


@dataclass
class DetectorRegistry:
    """Simple in-module registry so detectors can be added later."""

    detectors: list[ImageDetector]

    def available_detectors(self) -> list[ImageDetector]:
        return [detector for detector in self.detectors if detector.is_available()]

    def run_all(self, image: Any) -> list[DetectorOutput]:
        outputs: list[DetectorOutput] = []
        for detector in self.detectors:
            if not detector.is_available():
                outputs.append(
                    DetectorOutput(
                        name=detector.name,
                        available=False,
                        score=None,
                        confidence=0.0,
                        reason="Detector is not available.",
                        detail="Unavailable detectors are not treated as fake evidence.",
                    )
                )
                continue
            try:
                outputs.append(detector.predict(image))
            except Exception as exc:  # noqa: BLE001 - boundary for model isolation
                outputs.append(
                    DetectorOutput(
                        name=detector.name,
                        available=False,
                        score=None,
                        confidence=0.0,
                        reason="Detector inference failed.",
                        detail=f"{type(exc).__name__}: {exc}",
                    )
                )
        return outputs
