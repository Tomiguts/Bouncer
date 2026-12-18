import time

from .parsers import parse
from .resolve import resolve


def check(text: str, budget_s: float = 10.0) -> dict:
    started = time.monotonic()
    result = dict(overall="EMPTY", findings=[], input_kind="unknown", errors=[], phantoms=[],
                  safe_command=None, truncated=False, model=None, llm_latency_ms=None)
    try:
        parsed = parse(text)
        packages, result["truncated"] = resolve(parsed)
        result.update(input_kind=parsed.kind, errors=parsed.errors)
        for package in packages:
            result["findings"].append(dict(**package, verdict="REVIEW", score=25, checked=[],
                errors=["Registry verification pending"], reasons=[dict(code="UNVERIFIED",
                detail="Registry verification pending", source="engine", points=25)]))
        if packages:
            result["overall"] = "REVIEW"
    except Exception as exc:
        result["errors"].append(f"Input could not be checked ({type(exc).__name__})")
    result["total_latency_ms"] = round((time.monotonic() - started) * 1000)
    return result
