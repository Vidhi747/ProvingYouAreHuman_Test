"""Image authenticity checking module (isolated).

This package provides the image-checking pipeline for /check/image integration.
No files outside api/image_checker should import from here except the API layer.
"""

from api.image_checker.service import ImageCheckError, check_image
from api.image_checker.version import VERSION

__all__ = ["check_image", "ImageCheckError", "VERSION"]
