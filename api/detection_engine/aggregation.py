"""Validation and aggregation for real per-frame fake-class probabilities."""

import math
from collections.abc import Iterable
from decimal import Decimal
from numbers import Real


def aggregate_frame_scores(scores: Iterable[float]) -> float:
    """Return the mean of real numeric fake-class probabilities in [0, 1]."""
    values = []
    for score in scores:
        if isinstance(score, bool) or not isinstance(score, (Real, Decimal)):
            raise ValueError("frame scores must be real numeric scalars, not strings or booleans")
        try:
            values.append(float(score))
        except (ValueError, OverflowError) as error:
            raise ValueError("frame scores must be finite probabilities in [0, 1]") from error
    if not values:
        raise ValueError("at least one frame score is required")
    if any(not math.isfinite(value) or value < 0.0 or value > 1.0 for value in values):
        raise ValueError("frame scores must be finite probabilities in [0, 1]")
    return math.fsum(values) / len(values)
