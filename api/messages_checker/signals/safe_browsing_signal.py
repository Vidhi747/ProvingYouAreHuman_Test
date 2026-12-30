"""Google Safe Browsing reputation signal.

Sends the submitted URL to Google's Safe Browsing lookup service and reports a
match. The URL itself is never opened, fetched or visited by this code.

API used (current version per Google's documentation):
  GET https://safebrowsing.googleapis.com/v5/urls:search?urls=<URL>&key=<KEY>
Response: {"threats":[{"url":...,"threatTypes":[...]}], "cacheDuration":"..."}

An empty threats list means no match.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from api.messages_checker.signals.base import (
    SEVERITY_CRITICAL,
    SignalResult,
    flagged,
    ok,
    unavailable,
)
from api.messages_checker.url_parser import ParsedUrl

ENV_VAR = "GOOGLE_SAFE_BROWSING_API_KEY"
ENDPOINT = "https://safebrowsing.googleapis.com/v5/urls:search"
DEFAULT_TIMEOUT = 3.0


def _read_env_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() == ENV_VAR:
                return value.strip().strip('"').strip("'")
    except OSError:
        return None
    return None


def _resolve_api_key(explicit: str | None) -> str | None:
    if explicit:
        return explicit
    value = os.environ.get(ENV_VAR)
    if value:
        return value
    # Look in the project root and the api folder.
    here = Path(__file__).resolve()
    candidates = [
        Path.cwd() / ".env",
        here.parents[3] / ".env",
        here.parents[2] / ".env",
    ]
    for candidate in candidates:
        found = _read_env_file(candidate)
        if found:
            return found
    return None


class SafeBrowsingSignal:
    """Same interface as every other signal: evaluate(parsed_url) -> SignalResult."""

    name = "safe_browsing"

    def __init__(
        self,
        api_key: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        endpoint: str = ENDPOINT,
    ) -> None:
        self._api_key = api_key
        self._timeout = timeout
        self._endpoint = endpoint
        self._resolved_key: str | None = None
        self._resolved = False

    def _key(self) -> str | None:
        if not self._resolved:
            self._resolved_key = _resolve_api_key(self._api_key)
            self._resolved = True
        return self._resolved_key

    def evaluate(self, parsed: ParsedUrl) -> SignalResult:
        key = self._key()
        if not key:
            return unavailable(
                self.name,
                "The reputation check was unavailable: no API key is configured.",
                detail="Set GOOGLE_SAFE_BROWSING_API_KEY in the server .env file.",
            )

        url = parsed.normalized
        try:
            params = urllib.parse.urlencode([("urls", url), ("key", key), ("alt", "json")])
            request_url = f"{self._endpoint}?{params}"
            request = urllib.request.Request(
                request_url, method="GET", headers={"Accept": "application/json"}
            )
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                raw = response.read().decode("utf-8", errors="replace")
            data = json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as exc:
            return unavailable(
                self.name,
                "The reputation check was unavailable: Google returned an error.",
                detail=f"HTTP status {exc.code}.",
            )
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return unavailable(
                self.name,
                "The reputation check was unavailable: the request failed or timed out.",
                detail=type(exc).__name__,
            )
        except (ValueError, json.JSONDecodeError):
            return unavailable(
                self.name,
                "The reputation check was unavailable: the response could not be read.",
                detail="Invalid JSON.",
            )

        threats = data.get("threats") or []
        if threats:
            types = sorted({t for entry in threats for t in (entry.get("threatTypes") or [])})
            label = ", ".join(types) if types else "a known threat"
            return flagged(
                self.name,
                f"Google Safe Browsing flagged this link as: {label}.",
                1.0,
                detail="The URL was sent to Google's lookup service. The page was not opened.",
                severity=SEVERITY_CRITICAL,
            )

        return ok(
            self.name,
            "Google Safe Browsing found no match for this link.",
            detail="The URL was sent to Google's lookup service. The page was not opened.",
        )
