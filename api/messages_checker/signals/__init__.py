"""One module per signal. Every link signal has the same interface."""

from api.messages_checker.signals.base import SignalResult, flagged, ok, unavailable
from api.messages_checker.signals.lookalike_signal import LookalikeSignal
from api.messages_checker.signals.safe_browsing_signal import SafeBrowsingSignal

__all__ = [
    "SignalResult",
    "flagged",
    "ok",
    "unavailable",
    "LookalikeSignal",
    "SafeBrowsingSignal",
]
