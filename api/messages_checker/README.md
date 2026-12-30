# Link check (messages.link_check)

Checks a submitted link against deepfake-fraud tricks without ever opening,
fetching, resolving or visiting it. No network call is made while checking.

## Signals

- `lookalike_domain`: compares the real registered domain with a config list of
  trusted domains. Catches IP hosts, `@` tricks, punycode, brand names in
  misleading subdomains, character swaps (`paypa1.com`) and typos. A genuine
  subdomain of a trusted domain is not flagged.
- `urgency_language`: a small keyword rule on the message text.
- `safe_browsing`: Google Safe Browsing v5 lookup. Sends the URL to Google's
  lookup service (the page is never opened). A match flags the link. If the key
  is missing or the request fails, the signal is "unavailable", never "passed".

A flagged signal is never averaged down. The combined score is at least the
highest flagged signal, and a critical flag has a floor above the reject line.

## Add a signal

1. Add one file in `signals/` with a class that has `name` and
   `evaluate(parsed_url) -> SignalResult`.
2. Add it to the list in `service._get_default_signals()`.
3. Add its score to `config/link_check.json` if it needs a threshold.

## Run

```bash
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
```

## Test

```bash
python -m pytest tests/test_messages_checker.py tests/test_api.py -q
```

## Limits

- No redirect or open-redirect check is done, because the URL is never opened.
- If a signal is unavailable, the result is "unable to check" (REVIEW, MEDIUM
  risk). It is never signed as low risk or verified.
- Text-only messages (no link) still run the keyword rule.
- `api/requirements.txt` is UTF-16 with a BOM; pip reads it as-is.
- Set `GOOGLE_SAFE_BROWSING_API_KEY` in `.env` to enable the reputation signal.
- When no signal flags a link, the result says "No known warning signs found."
  It is never called "safe".
