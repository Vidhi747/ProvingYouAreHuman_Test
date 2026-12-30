# Third-party notices

This repository incorporates or adapts components from third-party projects.
The notices below are required provenance/redistribution information, not
confirmation that every binary checkpoint or commercial use is cleared.

## AASIST

`api/detection_engine/aasist.py` and
`api/detection_engine/aasist_model.py` derive their architecture and inference
adaptation from clovaai/AASIST.

Copyright (c) 2021-present NAVER Corp.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Source: https://github.com/clovaai/aasist

This notice applies to upstream source code only. It does not establish rights
for `AASIST.pth`.

## SyncNet Python

`api/detection_engine/syncnet.py` and its surrounding preprocessing/crop
adaptations derive from joonson/syncnet_python.

Copyright (c) 2016-present Joon Son Chung.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Source: https://github.com/joonson/syncnet_python

This MIT notice applies to repository source code only. It does not clear the
Oxford `syncnet_v2.model` checkpoint or establish a commercial redistribution
grant for that checkpoint.

## DeepfakeBench / Xception

`api/detection_engine/xception.py` and DeepfakeBench-derived face alignment
and crop behavior in `api/detection_engine/face_crop.py` follow DeepfakeBench
architecture/preprocessing conventions.

Copyright (c) 2023, CUHK(SZ). All rights reserved.

The DeepfakeBench repository states that it is licensed under the Creative
Commons Attribution-NonCommercial 4.0 International license:
https://creativecommons.org/licenses/by-nc/4.0/

The exact checkpoint-specific Xception terms have not been established.
Xception and related DeepfakeBench-derived modules must remain under
noncommercial review and are not cleared for public or commercial
redistribution until rights are confirmed.

Source: https://github.com/SCLBD/DeepfakeBench

## MediaPipe

MediaPipe runtime and task APIs are Apache-2.0 licensed.

Source: https://github.com/google-ai-edge/mediapipe

The existing `api/liveness/face_landmarker.task` asset and any separately
supplied Detection Engine task asset remain separate model artifacts. Preserve
the exact upstream model card and Apache notices when redistributing an asset.
The local face-landmarker SHA-256 recorded by the source audit is
`64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`.

## Other dependencies

NumPy, OpenCV, PyTorch, FastAPI, and the remaining Python packages retain
their own package licenses and distribution notices. This file does not vendor
those licenses or third-party native binaries.
