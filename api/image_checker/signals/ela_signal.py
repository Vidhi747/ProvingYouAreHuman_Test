"""Error Level Analysis (ELA) signal (Layer 2).

This is an exploratory forensic signal. It can be noisy (especially for JPEG/resaved images)
and must not be treated as definitive proof.
"""

from __future__ import annotations

import io
from typing import Any

from api.image_checker.signals.base import flagged, ok, unavailable

try:  # pragma: no cover
    from PIL import Image, ImageChops, ImageStat
except Exception:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageChops = None  # type: ignore[assignment]
    ImageStat = None  # type: ignore[assignment]

try:  # pragma: no cover
    import numpy as np
except Exception:  # pragma: no cover
    np = None  # type: ignore[assignment]


class ElaSignal:
    name = "ela_anomaly"

    def evaluate(self, image: Any):
        if Image is None or ImageChops is None or ImageStat is None:
            return unavailable(
                self.name,
                "ELA unavailable because Pillow is not installed.",
                detail="Install Pillow to enable ELA analysis.",
            )
        if image is None:
            return unavailable(
                self.name,
                "ELA could not run because no decoded image was provided.",
                detail="Image decoding must succeed before ELA analysis.",
            )

        try:
            pil_image = image.image if hasattr(image, "image") else image
            if not hasattr(pil_image, "convert"):
                return unavailable(
                    self.name,
                    "ELA could not run on the provided image object.",
                    detail="Expected a PIL image or DecodedImage.image.",
                )

            original = pil_image.convert("RGB")
            fmt = str(getattr(image, "format", "") or getattr(pil_image, "format", "") or "").upper()
            # ELA is most meaningful for JPEG-like recompression. For PNG/WEBP we still compute but reduce weight via score capping.
            buffer = io.BytesIO()
            original.save(buffer, format="JPEG", quality=90, optimize=False)
            buffer.seek(0)
            recompressed = Image.open(buffer).convert("RGB")

            ela = ImageChops.difference(original, recompressed)
            stat = ImageStat.Stat(ela)
            mean_diff = sum(stat.mean) / max(1, len(stat.mean))  # 0..255
            std_diff = sum(stat.stddev) / max(1, len(stat.stddev))
            extrema = ela.getextrema()
            max_channel_diff = max(channel_max for _, channel_max in extrema)
            ela_mean_norm = mean_diff / 255.0
            ela_max_norm = max_channel_diff / 255.0
            ela_std_norm = min(1.0, std_diff / 128.0)

            high_diff_ratio = None
            if np is not None:
                arr = np.asarray(ela, dtype=np.uint8)
                # Ratio of pixels with noticeable recompression error in any channel.
                high_diff_ratio = float((arr.max(axis=2) >= 25).mean())
                p95 = float(np.percentile(arr.max(axis=2), 95)) / 255.0
            else:
                p95 = None

            # Heuristic normalized score (exploratory only).
            score = 0.0
            score += min(0.45, ela_mean_norm * 3.5)
            score += min(0.25, ela_std_norm * 0.8)
            score += min(0.30, ela_max_norm * 0.35)
            if high_diff_ratio is not None:
                score += min(0.25, high_diff_ratio * 1.2)
            if fmt and fmt != "JPEG":
                # PNG/WEBP recompression artifacts are less interpretable for classic ELA.
                score *= 0.6
            score = max(0.0, min(1.0, score))

            evidence = {
                "format": fmt or None,
                "ela_mean": round(mean_diff, 4),
                "ela_stddev": round(std_diff, 4),
                "ela_max_channel_diff": int(max_channel_diff),
                "ela_mean_norm": round(ela_mean_norm, 6),
                "ela_max_norm": round(ela_max_norm, 6),
                "high_diff_pixel_ratio": round(high_diff_ratio, 6) if high_diff_ratio is not None else None,
                "p95_diff_norm": round(p95, 6) if p95 is not None else None,
            }

            detail = (
                f"ELA mean={mean_diff:.2f}, std={std_diff:.2f}, max={max_channel_diff}, "
                f"high-diff-ratio={high_diff_ratio:.3f}" if high_diff_ratio is not None else
                f"ELA mean={mean_diff:.2f}, std={std_diff:.2f}, max={max_channel_diff}."
            )
            detail += " ELA is exploratory and not definitive; compression/resave can create false positives."

            if score >= 0.45:
                return flagged(
                    self.name,
                    "ELA found localized recompression inconsistencies worth review.",
                    value=score,
                    detail=detail,
                    severity="warning",
                    evidence=evidence,
                )

            return ok(
                self.name,
                "ELA did not show strong recompression anomalies.",
                value=score,
                detail=detail,
                evidence=evidence,
            )
        except Exception as exc:  # noqa: BLE001
            return unavailable(
                self.name,
                "ELA analysis failed.",
                detail=f"{type(exc).__name__}: {exc}",
            )
