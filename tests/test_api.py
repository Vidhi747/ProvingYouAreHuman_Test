import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from api.fusion import fuse_scores
from api.signing import sign_verdict, verify_verdict


def test_fusion_verdicts():
    honest = [
        {"module": "video", "score": 0.1, "confidence": 0.9, "signals": []},
        {"module": "voice", "score": 0.2, "confidence": 0.8, "signals": []},
    ]
    res = fuse_scores(honest)
    assert res["verdict"] == "verify", f"Expected verify, got {res}"

    suspicious = [
        {"module": "video", "score": 0.65, "confidence": 0.9, "signals": [{"name": "lip_sync_mismatch", "value": 0.8}]},
    ]
    res = fuse_scores(suspicious)
    assert res["verdict"] == "review", f"Expected review, got {res}"

    res = fuse_scores(honest, liveness_passed=False)
    assert res["verdict"] == "reject", f"Expected reject, got {res}"

    zero_conf = [
        {"module": "video", "score": 0.0, "confidence": 0.0, "signals": []},
    ]
    res = fuse_scores(zero_conf)
    assert res["verdict"] == "review", f"Expected review, got {res}"


def test_signing_valid_tampered_expired():
    payload = {"verdict_id": "test-1", "session_id": "sess-1", "verdict": "verify"}

    token = sign_verdict(payload, expires_minutes=5)
    check = verify_verdict(token)
    assert check["valid"] is True, f"Expected valid token, got {check}"

    bad_token = token[:-4] + "XXXX"
    check = verify_verdict(bad_token)
    assert check["valid"] is False, f"Expected tampered token to fail, got {check}"

    expired_token = sign_verdict(payload, expires_minutes=-1)
    check = verify_verdict(expired_token)
    assert check["valid"] is False, f"Expected expired token to fail, got {check}"


if __name__ == "__main__":
    test_fusion_verdicts()
    print("PASS: fusion verdicts (honest, suspicious, failed liveness, zero-confidence)")
    test_signing_valid_tampered_expired()
    print("PASS: verdict signing (valid, tampered, expired)")
    print("\nALL TESTS PASSED!")
