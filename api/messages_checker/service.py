"""Run the link check and build the shared response.

Flow:
  validate URLs -> run every link signal per URL -> take the worst URL ->
  run the text signal -> take the higher risk -> build the response.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from api.messages_checker.scoring import assess, classify, headline_for, warning_for
from api.messages_checker.signals import LookalikeSignal, SafeBrowsingSignal
from api.messages_checker.signals.base import SignalResult
from api.messages_checker.signals.text_signal import TextSignal
from api.messages_checker.url_parser import (
    InvalidUrlError,
    collect_targets,
    parse_url,
    split_url_field,
    unsupported_scheme,
)
from api.messages_checker.version import VERSION

CONFIG_PATH = Path(__file__).parent / "config" / "link_check.json"

_default_link_signals: list | None = None


def _load_config(config_path: str | None = None) -> dict:
    with open(config_path or CONFIG_PATH, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _get_default_signals() -> list:
    global _default_link_signals
    if _default_link_signals is None:
        _default_link_signals = [LookalikeSignal(), SafeBrowsingSignal()]
    return _default_link_signals


def _signal_payload(result: SignalResult) -> dict:
    detail = f"{result.reason} {result.detail}".strip()
    return {
        "name": result.name,
        "value": round(result.score, 4),
        "detail": detail,
        "severity": result.severity,
        "status": result.status,
    }


def check(
    url_field: str | None = None,
    text: str | None = None,
    *,
    link_signals: list | None = None,
    text_signal: TextSignal | None = None,
    config_path: str | None = None,
) -> dict:
    """Check every link in url_field and text, plus the message text.

    Raises InvalidUrlError when the input cannot be checked.
    """
    config = _load_config(config_path)
    started = time.perf_counter()

    url_field = url_field or ""
    text = (text or "").strip()
    if not url_field.strip() and not text:
        raise InvalidUrlError("Enter a message or a link to check.")

    scheme = unsupported_scheme(url_field)
    if scheme is not None:
        raise InvalidUrlError(
            f"Only http and https links are supported, not '{scheme}'."
        )

    if url_field.strip() and not split_url_field(url_field):
        raise InvalidUrlError(
            "The link field does not contain an http or https link. "
            "Paste the full link, for example https://example.com/login."
        )

    targets, field_targets, skipped = collect_targets(
        url_field,
        text,
        max_urls=int(config.get("max_urls_per_check", 5)),
    )

    signals = list(link_signals) if link_signals is not None else list(_get_default_signals())
    text_check = text_signal or TextSignal(config_path)

    url_assessments = []
    invalid_urls: list[str] = []
    field_keys = {token.lower() for token in field_targets}

    for token in targets:
        try:
            parsed = parse_url(token)
        except InvalidUrlError as exc:
            if token.lower() in field_keys:
                raise InvalidUrlError(str(exc)) from exc
            invalid_urls.append(f"'{token}' was not checked: {exc}")
            continue
        results = [signal.evaluate(parsed) for signal in signals]
        url_assessments.append((parsed, results, assess(results, config)))

    if not url_assessments and invalid_urls:
        raise InvalidUrlError(invalid_urls[0])

    worst = None
    if url_assessments:
        worst = max(
            url_assessments,
            key=lambda item: (item[2].score, len(item[2].flagged)),
        )

    text_result: SignalResult | None = None
    text_assessment = None
    if text:
        text_result = text_check.evaluate(text)
        text_assessment = assess([text_result], config)

    flagged_reasons: list[str] = []
    unavailable_reasons: list[str] = []
    ok_reasons: list[str] = []
    if worst is not None:
        flagged_reasons.extend(result.reason for result in worst[2].flagged)
        unavailable_reasons.extend(result.reason for result in worst[2].unavailable)
        ok_reasons.extend(result.reason for result in worst[1] if result.available and not result.flagged)
    if text_result is not None:
        if text_result.flagged:
            flagged_reasons.append(text_result.reason)
        elif not text_result.available:
            unavailable_reasons.append(text_result.reason)
        else:
            ok_reasons.append(text_result.reason)

    link_score = worst[2].score if worst is not None else 0.0
    text_score = text_assessment.score if text_assessment is not None else 0.0

    any_flag = bool(flagged_reasons)
    unable = (not any_flag) and bool(unavailable_reasons)

    if any_flag:
        score = max(link_score, text_score)
    elif unable:
        score = float(config.get("unable_score", 0.5))
    else:
        score = max(link_score, text_score)

    status, risk_level = classify(score, unable)
    headline = headline_for(status, unable)
    if worst is None and not unable:
        headline = {
            "VERIFY": "No known warning signs found.",
            "REVIEW": "Review this message before you act.",
            "REJECT": "High-risk message. Do not act on it.",
        }[status]

    if unable:
        warning = warning_for("REVIEW", True)
    elif flagged_reasons:
        warning = "Warning: " + flagged_reasons[0]
    else:
        warning = warning_for(status, False)

    reasons = flagged_reasons + unavailable_reasons
    if not reasons:
        reasons = ok_reasons

    signals_out: list[dict] = []
    if worst is not None:
        signals_out.extend(_signal_payload(result) for result in worst[1])
    if text_result is not None:
        signals_out.append(_signal_payload(text_result))

    return {
        "module": config.get("module", "messages.link_check"),
        "score": round(score, 4),
        "confidence": float(config.get("confidence", 0.85)),
        "signals": signals_out,
        "latency_ms": int((time.perf_counter() - started) * 1000),
        "version": VERSION,
        "status": status,
        "riskLevel": risk_level,
        "headline": headline,
        "warning": warning,
        "reasons": reasons,
        "urlsChecked": [parsed.normalized for parsed, _, _ in url_assessments],
        "urlsSkipped": skipped,
        "invalidUrls": invalid_urls,
        "unableToCheck": unable,
    }
