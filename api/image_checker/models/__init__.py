"""Model adapters for image-checking (all optional)."""

from api.image_checker.models.base import DetectorRegistry, ImageDetector
from api.image_checker.models.community_forensics_adapter import CommunityForensicsAdapter
from api.image_checker.models.universal_fake_detect import UniversalFakeDetectAdapter

__all__ = [
    "DetectorRegistry",
    "ImageDetector",
    "CommunityForensicsAdapter",
    "UniversalFakeDetectAdapter",
]
