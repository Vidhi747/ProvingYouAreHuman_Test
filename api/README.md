# Core API (Proving You're Human)

This folder is the backend that connects everything together. It receives scores from the detection, liveness, and message checks, combines them into one verdict (VERIFY, REVIEW, or REJECT), puts a tamper-proof digital stamp on the result, and saves only basic text records (never photos, videos, or audio).

## How to run it

From the repository root in PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r api\requirements.txt
python -m pip install -r api\requirements-mediapipe.txt

# Install when running Xception, AASIST, or SyncNet model inference.
python -m pip install -r api\requirements-model.txt

# Install when running the tests.
python -m pip install -r api\requirements-test.txt

# Optional: point to a local directory containing authorized model checkpoints.
$env:DETECTION_ASSET_DIR = 'D:\path\to\pretrained'

python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs to inspect and test the API endpoints.

Run the unit tests from the repository root:

```powershell
python -m unittest discover -s tests -v
```

`tests\test_api.py` also contains standalone checks that are not collected by `unittest` discovery; run them separately with `python tests\test_api.py`.

## What each file does

- main.py: connects all URLs to the frontend and handles requests
- schemas.py: checks that every module sends data in the right format
- fusion.py & config.json: combines module scores into VERIFY, REVIEW, or REJECT
- signing.py: creates and checks the tamper-proof Ed25519 digital signature
- db.py: saves basic metadata in SQLite (no raw media), handles revoking verdicts, consent withdrawal, and 30-day cleanup
- requirements*.txt: base, optional MediaPipe/model runtime, and test dependencies
- detection_engine/: model-independent orchestration, frame/audio preprocessing, strict checkpoint adapters, landmark, crop, and Media Foundation integration
- detection_schemas.py / detection_service.py: additive detection API contracts and lazy asset loading

## Main endpoints

- POST /consent — saves accept/decline consent choice (declining sends users to the code fallback)
- POST /consent/withdraw — deletes a session's results and verdict, keeping only a minimal withdrawn record
- POST /detect/{sessionId} — checks video/audio and returns a signed verdict when complete
- POST /detect/video — uploads media for independent Detection Engine evidence; MP4 embedded-audio analysis is enabled only when authorized assets are supplied
- POST /detect/voice — uploads a bounded PCM WAV for optional AASIST evidence
- GET /liveness/challenge — returns a random liveness prompt
- POST /liveness/{challengeId}/verify — checks the liveness challenge response
- POST /fallback/init and POST /fallback/verify — non-biometric one-time code flow
- POST /check/message — checks links/messages and returns a signed verdict
- POST /verdict/verify — checks if a signed verdict is valid, expired, revoked, or tampered with
- GET /verdict — returns saved sessions for the Admin Dashboard
- POST /verdict/revoke — cancels an issued verdict
- POST /admin/cleanup — manually deletes expired challenges and sessions older than 30 days
- GET /public-key — shares the public key so anyone can verify verdicts
- WS /ws/verify — sends live updates to the call screen

## Secrets and privacy

- Secret signing keys (*.pem), .env files, and the local database (audit.db) are ignored by Git and never uploaded to GitHub.
- For cloud hosting, set VERDICT_PRIVATE_KEY as a secret environment variable.
- No raw face images, video frames, or voice recordings are ever stored.

## Current status / known limits

- Score fusion, Ed25519 signing, verification, revocation, consent withdrawal, cleanup, and the SQLite audit log are real and working.
- The legacy `POST /detect/{session_id}` session/demo route still returns scenario-based mock scores and is separate from the Detection Engine endpoints. `POST /check/message` uses rule-based URL and message heuristics.
- The Detection Engine video/audio pipeline, preprocessing, face-landmark handling, and Xception, AASIST, and SyncNet adapters are integrated. Learned-model inference requires the corresponding external checkpoints; model weights are not bundled. Set `DETECTION_ASSET_DIR` to the directory containing `xception_best.pth`, `AASIST.pth`, and `syncnet_v2.model` when authorized to use them. A missing component is unavailable, not replaced with a mock score; the video endpoint currently returns 503 if SyncNet is unavailable, and the voice endpoint returns 503 if AASIST is unavailable.
- The active liveness challenge flow processes uploaded video using MediaPipe landmark assets; it is not just a mock score. MediaPipe runtime and the required landmark assets must be available.