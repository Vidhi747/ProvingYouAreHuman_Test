# Proving You're Human — Module Status Board

Last updated: Dec 26, 2026

| Module | Owner | Status | Notes |
|---|---|---|---|
| Core API (`api/main.py`) | Shravani | real | Live on Render (`https://provingyouarehuman-mcgonagall-cs30.onrender.com`) |
| Score Fusion (`api/fusion.py`) | Shravani | real | Unit-tested (honest, suspicious, failed liveness, zero-confidence) |
| Signed Verdicts (`api/signing.py`) | Shravani | real | Ed25519 JWT signing; `/public-key` verified live on Render |
| Audit Log & Cleanup (`api/db.py`) | Shravani | real | 5 SQLite tables, consent withdrawal & finalized 30-day cleanup (zero raw biometrics) |
| Privacy & Retention Rules | Kamakshi | real | Finalized at 30-day retention; implemented in `api/db.py` |
| Frontend Dashboard | Vidhi | in progress | Live Render URLs shared for frontend env vars |
| Hiring & IT Help-Desk Demos | Ridham | real | PR #2 and PR #6 merged into `main` (demo mode with consent safeguards) |
| Liveness Check (`api/liveness/`) | Kavya | real | PR #7 merged & wired into `/liveness/challenge` and `/liveness/{id}/verify` (live on Render) |
| Deepfake Detection (`/detect/video`, `/detect/voice`) | Kashish | mock | Waiting on real endpoint to replace mock score in `api/main.py` |
| Message Checker & Finance Demo | Samaira | mock | Waiting on real endpoint to replace mock check in `/check/message` |
| Automated Tests (`tests/test_api.py`) | Shravani | real | Fusion and signing tests passing |
| Docker & Cloud Hosting | Shravani | real | Live on Render (`$0 / month` free plan, OpenCV/MediaPipe libs installed) |
