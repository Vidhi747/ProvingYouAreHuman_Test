"""Ensemble scoring for image authenticity signals.

Design principles:
- Only available evidence contributes to the fake-likelihood score.
- Missing metadata/C2PA/models/forensics are neutral (unavailable), not fake evidence.
- Forensic signals (ELA/FFT) are weak indicators and cannot dominate alone.
- Low evidence coverage reduces confidence.
"""

from __future__ import annotations

from typing import Any

from api.image_checker.schemas import DetectorOutput, EnsembleResult, SignalResult

DEFAULT_CONFIG: dict[str, Any] = {
    "ensemble": {
        "base_confidence": 0.35,
        "model_weight": 0.55,
        "forensics_weight": 0.30,
        "metadata_weight": 0.15,
        "unavailable_signal_penalty": 0.10,
        "min_confidence": 0.10,
        "max_confidence": 0.95,
        "insufficient_evidence_score": 0.50,
        "insufficient_evidence_confidence": 0.20,
    }
}

# Signal groups control how much any one layer can influence the result.
SIGNAL_GROUPS = {
    "metadata_inconsistency": "metadata",
    "c2pa_provenance": "metadata",
    "ela_anomaly": "forensics",
    "fft_anomaly": "forensics",
}

GROUP_WEIGHTS = {
    "model": 0.55,
    "forensics": 0.30,
    "metadata": 0.15,
}


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


def _weighted_mean(pairs: list[tuple[float, float]]) -> float | None:
    total_weight = sum(weight for _, weight in pairs if weight > 0)
    if total_weight <= 0:
        return None
    return sum(value * weight for value, weight in pairs) / total_weight


def _signal_to_score(signal: SignalResult) -> float | None:
    """Convert a signal to a fake-likelihood contribution.

    Unavailable/ok signals do not contribute positive fake evidence.
    Flagged signals contribute their value.
    """
    if not signal.available:
        return None
    if signal.status == "flagged":
        return _clamp(signal.value)
    # "ok" means the check ran and did not find suspicious evidence.
    return 0.0


def aggregate_results(
    *,
    signal_results: list[SignalResult],
    detector_outputs: list[DetectorOutput],
    config: dict[str, Any] | None = None,
) -> EnsembleResult:
    cfg = (config or DEFAULT_CONFIG).get("ensemble", DEFAULT_CONFIG["ensemble"])
    min_conf = float(cfg.get("min_confidence", 0.10))
    max_conf = float(cfg.get("max_confidence", 0.95))
    base_conf = float(cfg.get("base_confidence", 0.35))
    unavailable_penalty = float(cfg.get("unavailable_signal_penalty", 0.10))

    # --- Model evidence (Layer 3) ---
    model_pairs: list[tuple[float, float]] = []
    for output in detector_outputs:
        if output.available and output.score is not None:
            weight = 1.0 if output.confidence is None else _clamp(output.confidence, 0.01, 1.0)
            model_pairs.append((_clamp(output.score), weight))
    model_score = _weighted_mean(model_pairs)

    # --- Signal evidence (Layers 1/2) ---
    grouped: dict[str, list[tuple[float, float]]] = {"metadata": [], "forensics": []}
    for signal in signal_results:
        group = SIGNAL_GROUPS.get(signal.name)
        if group is None:
            continue
        score = _signal_to_score(signal)
        if score is None:
            continue
        # Forensics are intentionally capped as weak indicators.
        weight = 0.6 if group == "forensics" else 1.0
        # "ok" signals carry low weight as benign context; flagged carry full weight.
        if signal.status == "ok":
            weight *= 0.25
        grouped[group].append((score, weight))

    metadata_score = _weighted_mean(grouped["metadata"])
    forensics_score = _weighted_mean(grouped["forensics"])

    component_scores: list[tuple[float, float]] = []
    if model_score is not None:
        component_scores.append((model_score, float(cfg.get("model_weight", GROUP_WEIGHTS["model"]))))
    if forensics_score is not None:
        component_scores.append((forensics_score, float(cfg.get("forensics_weight", GROUP_WEIGHTS["forensics"]))))
    if metadata_score is not None:
        component_scores.append((metadata_score, float(cfg.get("metadata_weight", GROUP_WEIGHTS["metadata"]))))

    combined_score = _weighted_mean(component_scores)

    # --- Confidence / coverage ---
    total_checks = len(signal_results) + len(detector_outputs)
    available_checks = sum(1 for s in signal_results if s.available) + sum(
        1 for d in detector_outputs if d.available and d.score is not None
    )
    unavailable_checks = max(0, total_checks - available_checks)
    coverage = (available_checks / total_checks) if total_checks else 0.0

    confidence = base_conf * (0.4 + 0.6 * coverage)
    confidence -= unavailable_checks * unavailable_penalty
    if model_score is not None:
        # Real model output increases confidence modestly; it does not make score definitive.
        confidence += 0.15 * min(1.0, len(model_pairs) / 1.0)
    if model_score is None and forensics_score is not None:
        # Forensics-only results are less confident.
        confidence -= 0.10
    confidence = _clamp(confidence, min_conf, max_conf)

    reasons: list[str] = []
    for signal in signal_results:
        if signal.flagged:
            reasons.append(signal.name)
    for output in detector_outputs:
        if output.available and output.score is not None and output.score >= 0.5:
            reasons.append(output.name)

    if combined_score is None:
        combined_score = float(cfg.get("insufficient_evidence_score", 0.50))
        confidence = min(confidence, float(cfg.get("insufficient_evidence_confidence", 0.20)))
        reasons.append("insufficient_evidence")
        summary = "No usable image evidence was available; result is inconclusive."
    else:
        # Keep forensics-only scores from looking definitive.
        if model_score is None and forensics_score is not None:
            combined_score = _clamp((combined_score * 0.7) + (0.5 * 0.3))
        if not reasons:
            reasons.append("no_strong_manipulation_signals")
        summary = "Image analysis completed using available signals."

    # De-duplicate reasons while preserving order.
    deduped_reasons: list[str] = []
    for reason in reasons:
        if reason not in deduped_reasons:
            deduped_reasons.append(reason)

    return EnsembleResult(
        score=_clamp(combined_score),
        confidence=_clamp(confidence),
        signals=signal_results,
        reasons=deduped_reasons,
        summary=summary,
    )
