"""Community Forensics adapter stub.

Kept as an explicit extension point; no inference implementation in Stage 4.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from api.image_checker.schemas import DetectorOutput


@dataclass
class CommunityForensicsAdapter:
    name: str = "community_forensics"
    enabled: bool = False

    def is_available(self) -> bool:
        return False

    def predict(self, image: Any) -> DetectorOutput:
        _ = image
        return DetectorOutput(
            name=self.name,
            available=False,
            score=None,
            confidence=0.0,
            reason="Community Forensics adapter is a stub.",
            detail="A compatible pretrained/local inference path must be verified before implementation.",
        )
