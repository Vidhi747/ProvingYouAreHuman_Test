"""Safe image I/O helpers.

Handles validation, decoding, normalization, and basic image safety checks.
No uploaded image bytes are written to disk.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any, Optional

from api.image_checker.schemas import ImageCheckError

# Optional dependencies.
try:  # pragma: no cover - exercised in environments with Pillow
    from PIL import Image, ImageFile, UnidentifiedImageError

    ImageFile.LOAD_TRUNCATED_IMAGES = False
except Exception:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageFile = None  # type: ignore[assignment]

    class UnidentifiedImageError(Exception):
        """Fallback when Pillow is unavailable."""


try:  # pragma: no cover
    import numpy as np
except Exception:  # pragma: no cover
    np = None  # type: ignore[assignment]


SUPPORTED_MIME_TO_FORMAT = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
}
SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}


@dataclass
class DecodedImage:
    """Container for decoded image data used by signals/detectors."""

    image: Any  # PIL.Image.Image when available
    rgb_array: Any | None  # numpy ndarray (H,W,3) uint8 when available
    format: Optional[str]
    mime_type: Optional[str]
    width: int
    height: int
    size_bytes: int
    metadata: dict[str, Any]
    exif: dict[str, Any]
    source_filename: Optional[str] = None
    source_content_type: Optional[str] = None


def sniff_image_mime(data: bytes) -> Optional[str]:
    """Return MIME type from magic bytes when recognized."""
    if len(data) >= 3 and data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 8 and data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "image/gif"
    if data.startswith(b"BM"):
        return "image/bmp"
    if data.startswith(b"II*\x00") or data.startswith(b"MM\x00*"):
        return "image/tiff"
    return None


def _normalize_content_type(content_type: str | None) -> str | None:
    if not content_type:
        return None
    return content_type.split(";", 1)[0].strip().lower() or None


def validate_upload_metadata(
    *,
    size_bytes: int,
    filename: str | None,
    content_type: str | None,
    max_upload_bytes: int,
    allowed_mime_types: list[str],
) -> str | None:
    """Validate cheap metadata before decoding. Returns normalized content type."""
    _ = filename  # filename is never trusted for type decisions.
    if size_bytes <= 0:
        raise ImageCheckError("Uploaded image is empty.")
    if max_upload_bytes > 0 and size_bytes > max_upload_bytes:
        raise ImageCheckError(f"Image exceeds maximum allowed size of {max_upload_bytes} bytes.")

    normalized = _normalize_content_type(content_type)
    allowed = {m.lower() for m in allowed_mime_types if m}
    if normalized and allowed and normalized not in allowed:
        raise ImageCheckError(f"Unsupported image content type: {content_type}")
    return normalized


def _extract_exif(image: Any) -> dict[str, Any]:
    """Extract EXIF as a JSON-safe plain dict; never raises."""
    exif_data: dict[str, Any] = {}
    if Image is None:
        return exif_data
    try:
        raw = image.getexif()
        if not raw:
            return exif_data
        # Map numeric tags to names when available.
        try:
            from PIL import ExifTags  # type: ignore

            tag_map = ExifTags.TAGS
        except Exception:
            tag_map = {}

        for key, value in list(raw.items()):
            name = tag_map.get(key, str(key))
            exif_data[str(name)] = _safe_exif_value(value)

            # Parse EXIF sub-IFD when present.
            if key == 0x8769 and hasattr(raw, "get_ifd"):
                try:
                    for sub_key, sub_val in raw.get_ifd(0x8769).items():
                        sub_name = tag_map.get(sub_key, str(sub_key))
                        exif_data[str(sub_name)] = _safe_exif_value(sub_val)
                except Exception:
                    continue
    except Exception:
        return {}
    return exif_data


def _safe_exif_value(value: Any) -> Any:
    """Convert EXIF values into small JSON-safe representations."""
    if value is None or isinstance(value, (str, int, float, bool)):
        if isinstance(value, str) and len(value) > 256:
            return value[:256] + "...<truncated>"
        return value
    if isinstance(value, bytes):
        if len(value) > 64:
            return f"<bytes:{len(value)}>"
        return value.hex()
    if isinstance(value, (list, tuple)):
        items = [_safe_exif_value(v) for v in list(value)[:20]]
        return items
    if hasattr(value, "numerator") and hasattr(value, "denominator"):
        try:
            den = float(value.denominator)
            return float(value.numerator) / den if den else None
        except Exception:
            return str(value)
    text = str(value)
    return text[:256] + "...<truncated>" if len(text) > 256 else text


def _collect_image_metadata(image: Any) -> dict[str, Any]:
    info = {}
    try:
        raw_info = getattr(image, "info", {}) or {}
        for key, value in raw_info.items():
            # Skip bulky/opaque fields.
            if str(key).lower() in {"exif", "icc_profile", "photoshop", "xmp", "makernote"}:
                continue
            info[str(key)] = _safe_exif_value(value)
    except Exception:
        info = {}
    return info


def decode_image_bytes(
    data: bytes,
    *,
    filename: str | None = None,
    content_type: str | None = None,
    max_upload_bytes: int = 10 * 1024 * 1024,
    allowed_mime_types: list[str] | None = None,
    max_pixels: int = 25_000_000,
) -> DecodedImage:
    """Decode image bytes safely. Raises ImageCheckError on invalid input."""
    allowed = allowed_mime_types or list(SUPPORTED_MIME_TO_FORMAT.keys())
    normalized_content_type = validate_upload_metadata(
        size_bytes=len(data),
        filename=filename,
        content_type=content_type,
        max_upload_bytes=max_upload_bytes,
        allowed_mime_types=allowed,
    )

    sniffed_mime = sniff_image_mime(data)
    if sniffed_mime == "image/gif" or sniffed_mime == "image/bmp" or sniffed_mime == "image/tiff":
        raise ImageCheckError(f"Unsupported image format: {sniffed_mime}")
    if sniffed_mime is None:
        raise ImageCheckError("Unsupported or unrecognized image format.")
    if allowed and sniffed_mime not in {m.lower() for m in allowed}:
        raise ImageCheckError(f"Unsupported image format: {sniffed_mime}")

    # If caller provided a content type, require it to be compatible with bytes.
    if normalized_content_type and normalized_content_type != sniffed_mime:
        raise ImageCheckError(
            f"Declared content type '{normalized_content_type}' does not match detected image type '{sniffed_mime}'."
        )

    if Image is None:
        raise ImageCheckError(
            "Image decoding dependency is unavailable (Pillow). Install Pillow to enable image analysis."
        )

    # Decompression bomb guard.
    try:
        Image.MAX_IMAGE_PIXELS = max_pixels
    except Exception:
        pass

    try:
        with Image.open(io.BytesIO(data)) as img:
            img.load()  # force decode to catch truncation/corruption
            fmt = (img.format or "").upper() or SUPPORTED_MIME_TO_FORMAT.get(sniffed_mime)
            if fmt not in SUPPORTED_FORMATS:
                raise ImageCheckError(f"Unsupported image format: {fmt or 'unknown'}")

            width, height = img.size
            pixel_count = int(width) * int(height)
            if pixel_count <= 0:
                raise ImageCheckError("Image has invalid dimensions.")
            if max_pixels > 0 and pixel_count > max_pixels:
                raise ImageCheckError(
                    f"Image dimensions are too large ({width}x{height}={pixel_count} pixels)."
                )

            exif = _extract_exif(img)
            metadata = _collect_image_metadata(img)
            metadata.update(
                {
                    "format": fmt,
                    "mode": getattr(img, "mode", None),
                    "width": width,
                    "height": height,
                    "pixel_count": pixel_count,
                    "has_exif": bool(exif),
                }
            )

            normalized = img.convert("RGB")
            rgb_array = None
            if np is not None:
                rgb_array = np.asarray(normalized, dtype=np.uint8)

            return DecodedImage(
                image=normalized.copy(),
                rgb_array=rgb_array,
                format=fmt,
                mime_type=sniffed_mime,
                width=width,
                height=height,
                size_bytes=len(data),
                metadata=metadata,
                exif=exif,
                source_filename=filename,
                source_content_type=normalized_content_type or sniffed_mime,
            )
    except ImageCheckError:
        raise
    except UnidentifiedImageError as exc:
        raise ImageCheckError("Uploaded file is not a valid supported image.") from exc
    except (OSError, ValueError) as exc:
        raise ImageCheckError("Image is corrupted or could not be decoded safely.") from exc
    except Exception as exc:
        # Includes DecompressionBombError and unexpected decoder failures.
        name = type(exc).__name__.lower()
        if "decompressionbomb" in name:
            raise ImageCheckError("Image is too large to decode safely.") from exc
        raise ImageCheckError("Image could not be processed safely.") from exc
