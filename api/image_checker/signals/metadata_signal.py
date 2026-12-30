"""Metadata/properties signal (Layer 1).

Examines image metadata/EXIF properties for inconsistencies.
Missing metadata is reported as an observable signal but NOT treated as fake evidence.
"""

from __future__ import annotations

from typing import Any

from api.image_checker.signals.base import flagged, ok, unavailable


_SUSPICIOUS_SOFTWARE_MARKERS = (
    "stable diffusion",
    "automatic1111",
    "comfyui",
    "midjourney",
    "novelai",
    "firefly",
    "dall-e",
    "invokeai",
)
_EDITING_SOFTWARE_MARKERS = (
    "photoshop",
    "gimp",
    "lightroom",
    "affinity",
    "snapseed",
    "canva",
    "paint.net",
)


class MetadataSignal:
    name = "metadata_inconsistency"

    def evaluate(self, image: Any = None, *, metadata: dict[str, Any] | None = None):
        try:
            meta = dict(metadata or {})
            exif = meta.get("exif") if isinstance(meta.get("exif"), dict) else {}
            # Support being passed a DecodedImage-like object.
            if image is not None:
                if hasattr(image, "exif") and not exif:
                    exif = dict(getattr(image, "exif") or {})
                if hasattr(image, "metadata"):
                    base = dict(getattr(image, "metadata") or {})
                    base.update({k: v for k, v in meta.items() if k != "exif"})
                    meta = base
                if hasattr(image, "format") and "format" not in meta:
                    meta["format"] = getattr(image, "format")
                if hasattr(image, "width") and "width" not in meta:
                    meta["width"] = getattr(image, "width")
                if hasattr(image, "height") and "height" not in meta:
                    meta["height"] = getattr(image, "height")

            width = _as_int(meta.get("width"))
            height = _as_int(meta.get("height"))
            fmt = str(meta.get("format") or "").upper() or None
            if width is None or height is None or width <= 0 or height <= 0:
                return unavailable(
                    self.name,
                    "Image metadata is insufficient for metadata analysis.",
                    detail="Decoded image dimensions were unavailable.",
                )

            anomalies: list[str] = []
            benign_notes: list[str] = []
            suspicious_hits: list[str] = []

            if not exif:
                benign_notes.append("no EXIF metadata present (common for web/screenshot/processed images)")
            else:
                software = str(exif.get("Software") or exif.get("ProcessingSoftware") or "").strip()
                software_lower = software.lower()
                if software:
                    if any(marker in software_lower for marker in _SUSPICIOUS_SOFTWARE_MARKERS):
                        suspicious_hits.append(f"software tag contains generator/editor marker: {software}")
                    elif any(marker in software_lower for marker in _EDITING_SOFTWARE_MARKERS):
                        benign_notes.append(f"editing software tag present: {software}")

                exif_width = _as_int(exif.get("ExifImageWidth") or exif.get("PixelXDimension"))
                exif_height = _as_int(exif.get("ExifImageHeight") or exif.get("PixelYDimension"))
                if exif_width and exif_height and (exif_width != width or exif_height != height):
                    anomalies.append(
                        f"EXIF dimensions ({exif_width}x{exif_height}) differ from image dimensions ({width}x{height})"
                    )

                dt_original = exif.get("DateTimeOriginal") or exif.get("CreateDate")
                dt_digitized = exif.get("DateTimeDigitized")
                dt_modified = exif.get("DateTime") or exif.get("ModifyDate")
                if dt_original and dt_digitized and str(dt_original) != str(dt_digitized):
                    benign_notes.append("DateTimeOriginal and DateTimeDigitized differ")
                if dt_original and dt_modified and str(dt_original) != str(dt_modified):
                    benign_notes.append("capture and modify timestamps differ")

                orientation = exif.get("Orientation")
                if orientation not in (None, "", 1, "1"):
                    benign_notes.append(f"orientation tag present ({orientation})")

                # Inconsistent capture fields can be suspicious but are weak signals.
                make = exif.get("Make")
                model = exif.get("Model")
                if (make or model) and not (dt_original or dt_digitized):
                    anomalies.append("camera make/model present but capture timestamps are missing")

            # Format/property sanity checks.
            if fmt == "PNG" and exif:
                benign_notes.append("PNG contains EXIF-like metadata (unusual but possible)")
            if width < 16 or height < 16:
                anomalies.append(f"image dimensions are unusually small ({width}x{height})")
            aspect = max(width, height) / max(1, min(width, height))
            if aspect > 12:
                benign_notes.append(f"extreme aspect ratio ({aspect:.2f}:1)")

            score = 0.0
            # Missing EXIF is not manipulation evidence.
            if suspicious_hits:
                score += min(0.6, 0.35 + 0.1 * (len(suspicious_hits) - 1))
            if anomalies:
                score += min(0.35, 0.12 * len(anomalies))
            score = max(0.0, min(1.0, score))

            details = []
            if suspicious_hits:
                details.append("Suspicious metadata indicators: " + "; ".join(suspicious_hits))
            if anomalies:
                details.append("Metadata anomalies: " + "; ".join(anomalies))
            if benign_notes:
                details.append("Notes: " + "; ".join(benign_notes[:6]))
            if not details:
                details.append("No notable metadata anomalies detected.")

            evidence = {
                "format": fmt,
                "width": width,
                "height": height,
                "has_exif": bool(exif),
                "exif_tag_count": len(exif),
                "anomalies": anomalies,
                "suspicious_hits": suspicious_hits,
                "notes": benign_notes[:8],
            }

            if score >= 0.35 and (suspicious_hits or anomalies):
                return flagged(
                    self.name,
                    "Metadata contains indicators that warrant review.",
                    value=score,
                    detail=" ".join(details),
                    severity="warning" if score < 0.7 else "critical",
                    evidence=evidence,
                )
            return ok(
                self.name,
                "No strong metadata manipulation indicators found.",
                value=score,
                detail=" ".join(details),
                evidence=evidence,
            )
        except Exception as exc:  # noqa: BLE001
            return unavailable(
                self.name,
                "Metadata analysis failed.",
                detail=f"{type(exc).__name__}: {exc}",
            )


def _as_int(value: Any) -> int | None:
    try:
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return int(value)
        text = str(value).strip()
        if not text:
            return None
        return int(float(text))
    except Exception:
        return None
