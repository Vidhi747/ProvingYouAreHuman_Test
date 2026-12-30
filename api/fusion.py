import json
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.json"


def load_config():
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)


def fuse_scores(module_results, liveness_passed=None):
    config = load_config()
    verify_max = config["verify_max"]
    reject_min = config["reject_min"]

    weighted_sum = 0.0
    total_confidence = 0.0
    reasons = []
    missing_module = False

    if not module_results:
        missing_module = True

    for result in (module_results or []):
        if not isinstance(result, dict):
            missing_module = True
            continue
        score = result.get("score")
        confidence = result.get("confidence")
        if score is None or confidence is None:
            missing_module = True
            continue
        weighted_sum += score * confidence
        total_confidence += confidence

        for signal in result.get("signals", []):
            if signal["value"] >= 0.5 and signal["name"] not in reasons:
                reasons.append(signal["name"])

    if total_confidence == 0:
        risk = 0.5
        verdict = "review"
        reasons.append("insufficient_confidence")
    else:
        risk = round(weighted_sum / total_confidence, 2)
        if risk < verify_max:
            verdict = "verify"
        elif risk <= reject_min:
            verdict = "review"
        else:
            verdict = "reject"

    if missing_module:
        if "missing_module_result" not in reasons:
            reasons.append("missing_module_result")
        if verdict == "verify":
            verdict = "review"

    if liveness_passed is False:
        verdict = "reject"
        if "liveness_challenge_failed" not in reasons:
            reasons.append("liveness_challenge_failed")

    return {"verdict": verdict, "risk": risk, "reasons": reasons}


if __name__ == "__main__":
    sample_honest = [
        {"module": "detection.video", "score": 0.12, "confidence": 0.85, "signals": []},
        {"module": "detection.voice", "score": 0.15, "confidence": 0.80, "signals": []},
    ]
    sample_suspicious = [
        {
            "module": "detection.video",
            "score": 0.80,
            "confidence": 0.90,
            "signals": [{"name": "lip_sync_mismatch", "value": 0.91}],
        },
        {"module": "detection.voice", "score": 0.20, "confidence": 0.30, "signals": []},
    ]

    print("Honest user:", fuse_scores(sample_honest, liveness_passed=True))
    print("Suspicious user:", fuse_scores(sample_suspicious, liveness_passed=None))
    print("Failed liveness:", fuse_scores(sample_honest, liveness_passed=False))