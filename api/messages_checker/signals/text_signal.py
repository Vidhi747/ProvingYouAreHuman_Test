"""Message text signal.

This is the keyword rule that the message checker already used, moved here so
the link check and the text check return the same signal shape. It is a rule,
not a model.
"""

from __future__ import annotations

import json
from pathlib import Path

from api.messages_checker.signals.base import (
    SEVERITY_WARNING,
    SignalResult,
    flagged,
    ok,
)

CONFIG_PATH = Path(__file__).parent.parent / "config" / "link_check.json"

HIGH_PRESSURE_TERMS = ("wire", "urgent", "transfer", "password", "mfa", "otp", "personal details", "social security", "aadhaar", "pan card", "kyc", "click the link", "click here", "do not share", "keep this confidential", "termination", "bank details", "card details", "cvv", "gift card", "payment required", "processing fee", "refund", "claim your prize", "lottery", "crypto", "guaranteed return", "double your money", "pay now", "overdue", "lucky", "verification code", "one-time password", "pin", "account suspended", "account locked", "unusual activity", "unauthorized login", "verify your account", "verify now", "confirm your identity", "reset your password", "immediately", "act now", "limited time", "final notice", "final warning", "last chance", "expires today", "permanently", "do not ignore", "within 24 hours", "delivery fee", "incomplete address", "reschedule delivery", "permanently returned", "customs fee", "held at customs", "remote access", "anydesk", "teamviewer")


class TextSignal:
    """Same result shape as the link signals, but reads the message text."""

    name = "urgency_language"

    def __init__(self, config_path: str | None = None) -> None:
        with open(config_path or CONFIG_PATH, "r", encoding="utf-8") as handle:
            self._config = json.load(handle)["text"]

    def evaluate(self, text: str) -> SignalResult:
        lowered = (text or "").lower()
        hits = [term for term in HIGH_PRESSURE_TERMS if term in lowered]
        if hits:
            return flagged(
                self.name,
                "The message uses high-pressure financial or account wording: "
                + ", ".join(hits)
                + ".",
                float(self._config.get("score", 0.58)),
                detail="Keyword rule. It reads the text, not the link.",
                severity=SEVERITY_WARNING,
            )
        return ok(
            self.name,
            "The message has no high-pressure financial or account wording.",
        )
