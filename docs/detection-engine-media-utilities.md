# Detection Engine media utilities

This repository includes the general-purpose, model-independent frame sampler
adapted from the Detection Engine's public Frame Processing Interface.

Import the utility from:

```python
from api.media import sample_video_frames

video = sample_video_frames("upload.mp4", sample_count=12)
for frame in video.frames:
    rgb_uint8_hwc = frame.rgb
    source_index = frame.frame_index
    timestamp_seconds = frame.timestamp_seconds
```

The sampler:

- decodes with OpenCV,
- uses actual sequentially decoded frame counts,
- returns evenly spaced, unique source frame indices,
- converts selected frames to contiguous RGB `uint8` HWC arrays,
- preserves source indices and available timestamps, and
- releases video captures on success and failure.

Invalid sample counts raise `ValueError`. Unreadable, empty, or undecodable
videos raise `VideoFrameSamplingError`.

This utility does not perform face detection, crop generation, liveness
checking, anti-spoof inference, score fusion, authentication, or identity
verification. Model-specific preprocessing, checkpoints, datasets, and
detection pipeline code remain outside this integration.
