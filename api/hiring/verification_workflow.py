
from time import perf_counter

from api.hiring.face_match import build_module_response
from api.fusion import fuse_scores


def verification_response(
    consent=False,
    cross_round=False
):
    start = perf_counter()

    module = (
        "hiring.cross_round"
        if cross_round
        else "hiring.face_match"
    )

    reason = (
        "comparison_not_validated"
        if consent
        else "consent_required"
    )

    return build_module_response(
        module=module,
        score=0.5,
        confidence=0.0,
        signals=[
            {"name": reason, "value": 1.0}
        ],
        latency_ms=int(
            (perf_counter() - start) * 1000
        )
    )


def fuse_hiring_results(
    module_results,
    liveness_passed=None,
    cross_round_required=True
):
    result = fuse_scores(
        module_results,
        liveness_passed=liveness_passed
    )

    required_modules = ["hiring.face_match"]

    if cross_round_required:
        required_modules.append(
            "hiring.cross_round"
        )

    for module in required_modules:

        reason = module + "_manual_review_required"

        if reason not in result["reasons"]:
            result["reasons"].append(reason)

    if result["verdict"] == "verify":
        result["verdict"] = "review"

    return result


if __name__ == "__main__":

    import json

    profile = verification_response(
        consent=True
    )

    cross_round = verification_response(
        consent=True,
        cross_round=True
    )

    print("PROFILE RESPONSE:")
    print(json.dumps(profile, indent=4))

    print("\nCROSS-ROUND RESPONSE:")
    print(json.dumps(cross_round, indent=4))

    results = [
        {
            "module": "detection.video",
            "score": 0.1,
            "confidence": 0.9,
            "signals": []
        },
        profile,
        cross_round
    ]

    print("\nSAFE FUSION RESULT:")

    print(json.dumps(
        fuse_hiring_results(
            results,
            liveness_passed=True
        ),
        indent=4
    ))
