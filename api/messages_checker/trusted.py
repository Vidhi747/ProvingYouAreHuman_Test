"""Trusted domain list shared by the signals."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config" / "trusted_domains.json"


@lru_cache(maxsize=1)
def load_trusted_domains(path: str | None = None) -> dict:
    with open(path or CONFIG_PATH, "r", encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache(maxsize=1)
def trusted_domains(path: str | None = None) -> tuple[str, ...]:
    data = load_trusted_domains(path)
    return tuple(domain.lower().strip(".") for domain in data.get("trusted_domains", []))


def match_trusted(host: str) -> str | None:
    """Return the trusted domain that owns this host, or None.

    A genuine subdomain of a trusted domain matches. A trusted name in a
    subdomain of another domain does not match.
    """
    host = host.lower().rstrip(".")
    for domain in trusted_domains():
        if host == domain or host.endswith("." + domain):
            return domain
    return None
