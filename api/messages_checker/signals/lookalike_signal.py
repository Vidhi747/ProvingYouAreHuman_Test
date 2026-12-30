"""Lookalike domain signal.

Compares the real registered domain with a config list of trusted domains and
catches: character swaps (paypa1.com), typos, punycode, brand names used in
misleading subdomains, '@' tricks and IP address hosts.

A genuine subdomain of a trusted domain is not flagged.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from api.messages_checker.signals.base import (
    SEVERITY_CRITICAL,
    SignalResult,
    flagged,
    ok,
)
from api.messages_checker.trusted import load_trusted_domains, match_trusted
from api.messages_checker.url_parser import ParsedUrl

CONFIG_PATH = Path(__file__).parent.parent / "config" / "link_check.json"

# Letters and digits that look the same in many fonts.
_HOMOGLYPHS = str.maketrans(
    {
        "0": "o",
        "1": "l",
        "3": "e",
        "4": "a",
        "5": "s",
        "6": "g",
        "7": "t",
        "8": "b",
        "9": "g",
        "$": "s",
        "@": "a",
        "!": "i",
    }
)
_TWO_LETTER_TRICKS = (("rn", "m"), ("vv", "w"), ("cl", "d"))
_JOINERS = re.compile(r"[\-_\.]")

MIN_SUBSTRING_BRAND_LENGTH = 5
MIN_DISTANCE_BRAND_LENGTH = 5
MAX_TYPO_DISTANCE = 2


def _normalise(text: str) -> str:
    lowered = text.lower().translate(_HOMOGLYPHS)
    for source, target in _TWO_LETTER_TRICKS:
        lowered = lowered.replace(source, target)
    return _JOINERS.sub("", lowered)


def _levenshtein(left: str, right: str) -> int:
    if left == right:
        return 0
    if not left:
        return len(right)
    if not right:
        return len(left)
    previous = list(range(len(right) + 1))
    for i, left_char in enumerate(left, start=1):
        current = [i]
        for j, right_char in enumerate(right, start=1):
            cost = 0 if left_char == right_char else 1
            current.append(
                min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost)
            )
        previous = current
    return previous[-1]


class LookalikeSignal:
    """Same interface as every other signal: evaluate(parsed_url) -> SignalResult."""

    name = "lookalike_domain"

    def __init__(
        self,
        config_path: str | None = None,
        trusted_path: str | None = None,
    ) -> None:
        with open(config_path or CONFIG_PATH, "r", encoding="utf-8") as handle:
            self._config = json.load(handle)["lookalike"]
        data = load_trusted_domains(trusted_path)
        self._trusted = [d.lower() for d in data.get("trusted_domains", [])]
        extras = {k.lower(): [t.lower() for t in v] for k, v in data.get("extra_brand_tokens", {}).items()}
        self._brands: list[tuple[str, str, tuple[str, ...]]] = []
        for domain in self._trusted:
            core = domain.split(".")[0]
            tokens = tuple(dict.fromkeys([core, *extras.get(domain, [])]))
            self._brands.append((domain, _normalise(core), tokens))

    def evaluate(self, parsed: ParsedUrl) -> SignalResult:
        critical = float(self._config.get("critical_score", 0.88))
        warning = float(self._config.get("warning_score", 0.65))

        if parsed.is_ip:
            return flagged(
                self.name,
                f"The link uses a raw IP address ({parsed.host}) instead of a domain name.",
                critical,
                detail="Phishing pages often hide behind a bare IP address because it has no brand name to check.",
            )

        if parsed.has_userinfo:
            real_domain = parsed.host
            return flagged(
                self.name,
                f"The link hides the real domain after an '@' sign. The real domain is {real_domain}.",
                critical,
                detail="Everything before the '@' is only a user name. A reader can mistake it for the domain.",
            )

        trusted_owner = match_trusted(parsed.host)
        if trusted_owner is not None:
            return ok(
                self.name,
                f"The registered domain '{trusted_owner}' is on the trusted list.",
                detail=f"Host '{parsed.host}' is '{trusted_owner}' or a genuine subdomain of it.",
            )

        if parsed.has_punycode:
            return flagged(
                self.name,
                f"The domain '{parsed.host}' uses punycode (an encoded international name) and is not on the trusted list.",
                critical,
                detail="Punycode can show one name in the address bar while the link points to another domain.",
            )
        registered = parsed.registered_domain.lower()
        registered_core = _normalise(registered.split(".")[0])
        subdomain_labels = [label for label in (parsed.subdomain or "").split(".") if label]

        for trusted, trusted_core, tokens in self._brands:
            for token in tokens:
                normalised_token = _normalise(token)
                if len(normalised_token) < MIN_DISTANCE_BRAND_LENGTH:
                    continue

                for label in subdomain_labels:
                    if normalised_token in _normalise(label):
                        return flagged(
                            self.name,
                            f"The brand name '{token}' appears in a subdomain of the unrelated domain '{registered}'.",
                            critical,
                            detail=f"Host '{parsed.host}' copies the name of '{trusted}' in front of another domain name.",
                        )

                if registered_core == normalised_token and registered != trusted:
                    return flagged(
                        self.name,
                        f"The domain '{registered}' copies the name of the trusted domain '{trusted}' but is not that domain.",
                        critical,
                        detail="The name matches a trusted brand, but the domain ending or the spelling differs.",
                    )

                if (
                    len(normalised_token) >= MIN_SUBSTRING_BRAND_LENGTH
                    and normalised_token in registered_core
                    and registered_core != normalised_token
                ):
                    return flagged(
                        self.name,
                        f"The domain '{registered}' adds words around the brand name '{token}' of '{trusted}'.",
                        critical,
                        detail="A trusted brand plus words such as 'login' or 'secure' is a common lookalike pattern.",
                    )

                distance = _levenshtein(registered_core, normalised_token)
                if (
                    MIN_DISTANCE_BRAND_LENGTH <= len(normalised_token)
                    and 0 < distance <= MAX_TYPO_DISTANCE
                    and abs(len(registered_core) - len(normalised_token)) <= MAX_TYPO_DISTANCE
                ):
                    return flagged(
                        self.name,
                        f"The domain '{registered}' looks like a misspelling of the trusted domain '{trusted}'.",
                        warning,
                        detail=f"Edit distance {distance} from the brand name '{token}'.",
                        severity=SEVERITY_CRITICAL,
                    )

        return ok(
            self.name,
            f"The registered domain '{registered}' is not on the trusted list and does not copy a listed brand.",
            detail=f"Host '{parsed.host}'.",
        )


__all__ = ["LookalikeSignal"]
