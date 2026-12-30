
from api.schemas import ModuleResponse


def build_module_response(
    module,
    score,
    confidence,
    signals,
    latency_ms
):
    response = ModuleResponse(
        module=module,
        score=score,
        confidence=confidence,
        signals=signals,
        latency_ms=latency_ms,
        version="0.1.0"
    )

    return response.model_dump()
