# Proving You're Human — Shared API Contract (v0.1.0)

Every module returns the same JSON shape so the Core API can fuse scores without knowing how each model works.
To change anything here, tell the whole team the same day.

## 1. Module Response (every detector & checker)

All scores and confidence values run from `0.0` to `1.0` (`score`: higher = more likely fake).

```json
{
  "module": "detection.video",
  "score": 0.87,
  "confidence": 0.74,
  "signals": [
    {"name": "lip_sync_mismatch", "value": 0.91},
    {"name": "eye_light_inconsistent", "value": 0.62}
  ],
  "latency_ms": 420,
  "version": "0.1.0"
}