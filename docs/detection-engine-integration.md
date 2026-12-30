# Detection Engine integration

The Detection Engine is integrated as an additive backend package under
`api/detection_engine`. Existing `/detect/{sessionId}` mock behavior and
`/liveness/*` challenge handling are preserved.

## API boundaries

- `POST /detect/video` accepts supported video uploads. MP4 files can use the
  embedded-audio orchestration path; non-MP4 uploads return metadata until a
  separately supplied format-specific implementation is configured.
- `POST /detect/voice` accepts bounded uncompressed PCM WAV audio for optional
  AASIST evidence.
- Detection evidence is returned as native model evidence. SyncNet offset,
  distance, and margin are not converted to probabilities or fused into the
  existing signed verdict.

## Asset loading

No checkpoints or model task files are committed. Set `DETECTION_ASSET_DIR`
to an external directory containing only assets you are authorized to use.
The optional default location is `api/models/pretrained`.

Expected names:

- `xception_best.pth`
- `AASIST.pth`
- `syncnet_v2.model`
- `face_landmarker.task`

Missing assets and missing model runtimes fail through explicit unavailable
states or `503` responses. They do not create fake scores or silently alter the
existing verdict endpoints.

## Dependency boundaries

- Base API runtime: `api/requirements.txt`
- Optional PyTorch model adapters: `api/requirements-model.txt`
- Optional isolated MediaPipe runtime: `api/requirements-mediapipe.txt`

Windows Media Foundation is an inbox Windows API path. It is not available in
the Linux Docker image and is not vendored. The application does not claim
Linux MP4 embedded-audio support.

## License and provenance boundary

The source review found unresolved redistribution terms for Xception and
SyncNet checkpoints and unresolved exact checkpoint terms for AASIST.
The exact face-landmarker asset has stronger Apache-2.0 evidence, but the
third-party mirror and notices must still be pinned.

Therefore no model weight or task file is included here. Source adapter code
is retained behind external asset loading and must not be represented as
clearance for commercial deployment.
