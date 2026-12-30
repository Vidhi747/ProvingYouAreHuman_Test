"""FFT/frequency-spectrum signal (Layer 2).

Exploratory frequency-domain analysis. Unusual spectra are not definitive proof.
"""

from __future__ import annotations

from typing import Any

from api.image_checker.signals.base import flagged, ok, unavailable

try:  # pragma: no cover
    import numpy as np
except Exception:  # pragma: no cover
    np = None  # type: ignore[assignment]

try:  # pragma: no cover
    import cv2
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore[assignment]

try:  # pragma: no cover
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None  # type: ignore[assignment]


class FftSignal:
    name = "fft_anomaly"

    def evaluate(self, image: Any):
        if np is None:
            return unavailable(
                self.name,
                "FFT analysis unavailable because NumPy is not installed.",
                detail="Install numpy to enable frequency-domain analysis.",
            )
        if image is None:
            return unavailable(
                self.name,
                "FFT could not run because no decoded image was provided.",
                detail="Image decoding must succeed before FFT analysis.",
            )

        try:
            gray = _to_gray_array(image)
            if gray is None:
                return unavailable(
                    self.name,
                    "FFT could not convert image to grayscale.",
                    detail="Expected a decoded RGB image/array.",
                )

            # Limit size for deterministic, cheap analysis.
            gray = _resize_gray(gray, max_side=512)
            arr = gray.astype(np.float32) / 255.0
            if arr.size == 0:
                return unavailable(self.name, "FFT could not run on empty image data.")

            # Window reduces edge artifacts.
            win_y = np.hanning(arr.shape[0]).astype(np.float32)
            win_x = np.hanning(arr.shape[1]).astype(np.float32)
            window = np.outer(win_y, win_x)
            windowed = arr * window

            fft = np.fft.fft2(windowed)
            fft_shift = np.fft.fftshift(fft)
            magnitude = np.abs(fft_shift)
            power = np.log1p(magnitude)

            h, w = power.shape
            cy, cx = h // 2, w // 2
            yy, xx = np.ogrid[:h, :w]
            rr = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
            r_max = max(1.0, float(np.sqrt(cy * cy + cx * cx)))
            r_norm = rr / r_max

            low_mask = r_norm <= 0.10
            mid_mask = (r_norm > 0.10) & (r_norm <= 0.35)
            high_mask = r_norm > 0.35
            # Exclude DC center from low-frequency stats.
            dc_mask = rr <= 2

            low_vals = power[low_mask & ~dc_mask]
            mid_vals = power[mid_mask]
            high_vals = power[high_mask]
            if low_vals.size == 0 or high_vals.size == 0:
                return unavailable(
                    self.name,
                    "FFT analysis could not compute frequency bands.",
                    detail="Image was too small or degenerate for frequency analysis.",
                )

            low_mean = float(np.mean(low_vals))
            mid_mean = float(np.mean(mid_vals)) if mid_vals.size else 0.0
            high_mean = float(np.mean(high_vals))
            total_mean = float(np.mean(power))
            high_ratio = high_mean / max(total_mean, 1e-6)
            mid_ratio = mid_mean / max(total_mean, 1e-6)
            low_to_high = low_mean / max(high_mean, 1e-6)

            # Radial profile smoothness/periodicity proxy.
            radial_profile = _radial_profile(power, rr, bins=64)
            radial_var = float(np.var(radial_profile)) if radial_profile.size else 0.0
            radial_diff = float(np.mean(np.abs(np.diff(radial_profile)))) if radial_profile.size > 1 else 0.0
            peakiness = float(np.max(radial_profile) / max(np.mean(radial_profile), 1e-6)) if radial_profile.size else 0.0

            # Heuristic score: unusual high-frequency dominance / spikes get a moderate score.
            score = 0.0
            if high_ratio > 0.95:
                score += min(0.35, (high_ratio - 0.95) * 0.8)
            if peakiness > 2.5:
                score += min(0.25, (peakiness - 2.5) * 0.08)
            if radial_diff > 0.35:
                score += min(0.20, (radial_diff - 0.35) * 0.4)
            if low_to_high < 1.2:
                score += min(0.20, (1.2 - low_to_high) * 0.25)
            # Natural images vary widely; keep this conservative.
            score = max(0.0, min(0.85, score))

            evidence = {
                "size_analyzed": [int(arr.shape[1]), int(arr.shape[0])],
                "low_mean": round(low_mean, 6),
                "mid_mean": round(mid_mean, 6),
                "high_mean": round(high_mean, 6),
                "total_mean": round(total_mean, 6),
                "high_ratio": round(high_ratio, 6),
                "mid_ratio": round(mid_ratio, 6),
                "low_to_high": round(low_to_high, 6),
                "radial_variance": round(radial_var, 6),
                "radial_diff_mean": round(radial_diff, 6),
                "radial_peakiness": round(peakiness, 6),
            }
            detail = (
                f"FFT ratios high/total={high_ratio:.3f}, low/high={low_to_high:.3f}, "
                f"radial peakiness={peakiness:.2f}. Frequency anomalies are indicative only."
            )

            if score >= 0.45:
                return flagged(
                    self.name,
                    "Frequency-domain pattern shows unusual spectral characteristics.",
                    value=score,
                    detail=detail,
                    severity="warning",
                    evidence=evidence,
                )
            return ok(
                self.name,
                "No strong frequency-domain anomaly detected.",
                value=score,
                detail=detail,
                evidence=evidence,
            )
        except Exception as exc:  # noqa: BLE001
            return unavailable(
                self.name,
                "FFT analysis failed.",
                detail=f"{type(exc).__name__}: {exc}",
            )


def _to_gray_array(image: Any):
    if image is None or np is None:
        return None
    arr = None
    if hasattr(image, "rgb_array") and getattr(image, "rgb_array") is not None:
        arr = np.asarray(getattr(image, "rgb_array"))
    elif hasattr(image, "image"):
        pil = getattr(image, "image")
        arr = np.asarray(pil.convert("RGB")) if hasattr(pil, "convert") else None
    elif isinstance(image, np.ndarray):
        arr = image
    elif Image is not None and hasattr(image, "convert"):
        arr = np.asarray(image.convert("RGB"))

    if arr is None:
        return None
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3 and arr.shape[2] >= 3:
        if cv2 is not None:
            return cv2.cvtColor(arr[:, :, :3].astype(np.uint8), cv2.COLOR_RGB2GRAY)
        # Luma conversion fallback.
        r = arr[:, :, 0].astype(np.float32)
        g = arr[:, :, 1].astype(np.float32)
        b = arr[:, :, 2].astype(np.float32)
        return (0.299 * r + 0.587 * g + 0.114 * b).astype(np.uint8)
    return None


def _resize_gray(gray: Any, *, max_side: int = 512):
    h, w = gray.shape[:2]
    scale = min(1.0, float(max_side) / float(max(h, w)))
    if scale >= 0.999:
        return gray
    new_w = max(8, int(w * scale))
    new_h = max(8, int(h * scale))
    if cv2 is not None:
        return cv2.resize(gray, (new_w, new_h), interpolation=cv2.INTER_AREA)
    # NumPy fallback: nearest-neighbor downsample.
    y_idx = (np.linspace(0, h - 1, new_h)).astype(int)
    x_idx = (np.linspace(0, w - 1, new_w)).astype(int)
    return gray[np.ix_(y_idx, x_idx)]


def _radial_profile(power: Any, rr: Any, *, bins: int = 64):
    max_r = float(rr.max())
    if max_r <= 0:
        return np.asarray([], dtype=np.float32)
    bin_size = max_r / bins
    profile = []
    for i in range(bins):
        lo = i * bin_size
        hi = (i + 1) * bin_size
        mask = (rr >= lo) & (rr < hi)
        if np.any(mask):
            profile.append(float(np.mean(power[mask])))
    return np.asarray(profile, dtype=np.float32)
