"""Parse and validate URLs. This module never opens, fetches or resolves a URL."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import tldextract

from api.messages_checker.version import VERSION

MAX_URL_LENGTH = 2048
MAX_URLS_PER_CHECK = 5

_SCHEME_RE = re.compile(r"^(?P<scheme>[a-zA-Z][a-zA-Z0-9+.\-]*)://")
_ANY_SCHEME_RE = re.compile(r"^(?P<scheme>[a-zA-Z][a-zA-Z0-9+.\-]*):")
_LABEL_RE = re.compile(r"^[a-z0-9_\-]+$")
_TRAILING_PUNCTUATION = ".,;:!?)]}'\">"
_SCHEME_URL_RE = re.compile(r"(?i)\bhttps?://[^\s<>\"'`]+")
_WWW_URL_RE = re.compile(r"(?i)\bwww\.[^\s<>\"'`]+")
_URL_SEPARATORS = re.compile(r"[\s,]+")

# Bundled public-suffix snapshot only. suffix_list_urls=() stops all network use.
_extractor = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)


class InvalidUrlError(ValueError):
    """The input cannot be checked as an http or https link."""


@dataclass
class ParsedUrl:
    raw: str
    normalized: str
    scheme: str
    host: str
    host_unicode: str
    labels: list[str]
    is_ip: bool
    has_userinfo: bool
    has_punycode: bool
    port: int | None
    path: str
    query: str
    registered_domain: str
    subdomain: str
    suffix: str
    scheme_added: bool = False
    notes: list[str] = field(default_factory=list)


def _clean(token: str) -> str:
    token = token.strip().strip(_TRAILING_PUNCTUATION)
    return token.rstrip(".")


def _to_ascii_host(host: str) -> str:
    try:
        return host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise InvalidUrlError("The link has a domain name that cannot be read.") from exc


def _registered_parts(host: str) -> tuple[str, str, str]:
    extracted = _extractor(host)
    if extracted.suffix:
        registered = f"{extracted.domain}.{extracted.suffix}" if extracted.domain else host
        return extracted.subdomain, registered, extracted.suffix

    labels = host.split(".")
    if len(labels) >= 2:
        # Reserved test/example names are not in the public suffix list.
        suffix = labels[-1]
        registered = ".".join(labels[-2:])
        return ".".join(labels[:-2]), registered, suffix
    return "", host, ""


def parse_url(raw: str) -> ParsedUrl:
    """Normalise one link. Raises InvalidUrlError with a clear message."""
    if raw is None:
        raise InvalidUrlError("Enter a link to check.")

    token = _clean(str(raw))
    if not token:
        raise InvalidUrlError("Enter a link to check.")
    if len(token) > MAX_URL_LENGTH:
        raise InvalidUrlError(f"The link is longer than {MAX_URL_LENGTH} characters.")
    if any(ch.isspace() for ch in token):
        raise InvalidUrlError("The link contains a space or a line break.")

    if token.startswith("//"):
        token = "https:" + token

    scheme_added = False
    if not _SCHEME_RE.match(token):
        match = _ANY_SCHEME_RE.match(token)
        if match:
            raise InvalidUrlError(
                f"Only http and https links are supported, not '{match.group('scheme').lower()}'."
            )
        token = f"https://{token}"
        scheme_added = True

    try:
        parts = urlsplit(token)
        port = parts.port
    except ValueError as exc:
        raise InvalidUrlError("The link has an invalid port or address.") from exc

    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise InvalidUrlError("Only http and https links are supported.")

    if not parts.netloc:
        raise InvalidUrlError("The link has no domain name.")

    try:
        host = parts.hostname or ""
    except ValueError as exc:
        raise InvalidUrlError("The link has an invalid domain name.") from exc
    if not host:
        raise InvalidUrlError("The link has no domain name.")

    host = host.rstrip(".")

    has_userinfo = "@" in parts.netloc
    is_ip = False
    notes: list[str] = []

    try:
        address = ipaddress.ip_address(host)
        is_ip = True
        host_unicode = host
        labels = [host]
        has_punycode = False
        registered = host
        subdomain = ""
        suffix = ""
    except ValueError:
        if not _LABEL_RE.match(host.replace(".", "").replace("-", "")):
            raise InvalidUrlError("The link has an invalid domain name.")
        if ":" in host:
            raise InvalidUrlError("The link has an invalid domain name.")
        if "." not in host:
            raise InvalidUrlError(
                "The link has no domain ending, for example .com or .org."
            )
        host_unicode = host
        ascii_host = _to_ascii_host(host)
        has_punycode = any(label.startswith("xn--") for label in ascii_host.split("."))
        host = ascii_host
        labels = host.split(".")
        subdomain, registered, suffix = _registered_parts(host)
        if has_punycode:
            notes.append("The domain name uses punycode encoding.")

    normalized = parts._replace(
        scheme=scheme, netloc=parts.netloc.lower(), path=parts.path or "/"
    ).geturl()

    return ParsedUrl(
        raw=str(raw).strip(),
        normalized=normalized,
        scheme=scheme,
        host=host,
        host_unicode=host_unicode,
        labels=labels,
        is_ip=is_ip,
        has_userinfo=has_userinfo,
        has_punycode=has_punycode,
        port=port,
        path=parts.path or "/",
        query=parts.query,
        registered_domain=registered,
        subdomain=subdomain,
        suffix=suffix,
        scheme_added=scheme_added,
        notes=notes,
    )


def unsupported_scheme(value: str | None) -> str | None:
    """Return a non web scheme such as 'ftp' or 'mailto', or None.

    A value such as 'paypal.com:8080' is a host with a port, not a scheme.
    """
    match = _ANY_SCHEME_RE.match((value or "").strip())
    if not match:
        return None
    scheme = match.group("scheme").lower()
    if scheme in ("http", "https") or "." in scheme:
        return None
    return scheme


def split_url_field(url_field: str | None) -> list[str]:
    """One link field may hold several links, separated by spaces, commas or lines."""
    if not url_field or not url_field.strip():
        return []
    return [token for token in _URL_SEPARATORS.split(url_field.strip()) if token]


def extract_url_tokens(text: str) -> list[str]:
    """Find links in a message, in order, without duplicates.

    A message link must have an http(s) scheme or start with 'www.', so file
    names and other dotted words are not treated as links.
    """
    if not text:
        return []

    found: list[str] = []
    seen: set[str] = set()
    for pattern in (_SCHEME_URL_RE, _WWW_URL_RE):
        for match in pattern.finditer(text):
            token = _clean(match.group(0))
            key = token.lower()
            if not token or key in seen:
                continue
            if any(key in other.lower() for other in found):
                continue
            seen.add(key)
            found = [other for other in found if other.lower() not in key]
            found.append(token)
    return found


def collect_targets(
    url_field: str | None,
    text: str | None,
    max_urls: int = MAX_URLS_PER_CHECK,
) -> tuple[list[str], list[str], int]:
    """Return (targets, links from the url field, number skipped by the limit)."""
    from_field = split_url_field(url_field)
    from_text = extract_url_tokens(text or "")

    seen: set[str] = set()
    unique: list[str] = []
    field_targets: list[str] = []
    for token in from_field + from_text:
        key = token.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(token)
        if len(from_field) > 0 and key in {t.lower() for t in from_field}:
            field_targets.append(token)

    targets = unique[:max_urls]
    skipped = max(0, len(unique) - len(targets))
    return targets, [t for t in field_targets if t in targets], skipped
