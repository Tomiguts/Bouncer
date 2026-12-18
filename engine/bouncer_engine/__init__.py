import math
import time
from concurrent.futures import ThreadPoolExecutor, wait

from .parsers import parse
from .registries import check_npm, check_pypi
from .registries.common import empty
from .resolve import resolve
from .scoring import finding, safe_command
from .typosquat import typosquat_of


def lookups(keys, deadline):
    pool = ThreadPoolExecutor(max_workers=25)
    pending = {}
    try:
        for eco, name in keys:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            client = check_pypi if eco == "pypi" else check_npm
            pending[(eco, name)] = pool.submit(client, name, min(3, remaining))
        if pending:
            wait(pending.values(), timeout=max(0, deadline - time.monotonic()))
        results = {}
        for eco, name in keys:
            info = empty(name, eco)
            info["error"] = "Registry verification exceeded the time budget"
            task = pending.get((eco, name))
            if task and task.done():
                try:
                    info = task.result()
                except Exception as exc:
                    info["error"] = f"Registry verification failed ({type(exc).__name__})"
            results[(eco, name)] = info
        return results
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def check(text: str, budget_s: float = 10.0) -> dict:
    started = time.monotonic()
    result = dict(overall="EMPTY", findings=[], input_kind="unknown", errors=[], phantoms=[],
                  safe_command=None, truncated=False, model=None, llm_latency_ms=None)
    try:
        if not isinstance(text, str) or len(text) > 20480 or len(text.encode()) > 20480:
            raise ValueError("Expected up to 20 KiB of UTF-8 text")
        if not math.isfinite(budget_s):
            raise ValueError("Expected a finite time budget")
        parsed = parse(text)
        packages, result["truncated"] = resolve(parsed)
        result.update(input_kind=parsed.kind, errors=parsed.errors)
        matches = {}
        keys = {(p["ecosystem"], p["name"]): None for p in packages}
        for p in packages:
            key = p["ecosystem"], p["name"]
            matches[key] = typosquat_of(p["name"], p["ecosystem"])
            if matches[key] and len(keys) < 25:
                keys[(key[0], matches[key]["target"])] = None
        metadata = lookups(keys, started + budget_s)
        for p in packages:
            key = p["ecosystem"], p["name"]
            match = matches[key]
            item = finding(p, metadata[key], match)
            if match and (key[0], match["target"]) in metadata:
                target = match["target"]
                replacement = dict(p, name=target, version=None)
                if finding(replacement, metadata[(key[0], target)], None)["verdict"] == "ALLOW":
                    item["suggestion"] = target
            if metadata[key]["exists"] is False:
                result["phantoms"].append(key[1])
            result["findings"].append(item)
            result["errors"].extend(f"{key[1]}: {e}" for e in item["errors"])
        levels = ("EMPTY", "ALLOW", "REVIEW", "BLOCK")
        if packages:
            result["overall"] = max((f["verdict"] for f in result["findings"]), key=levels.index)
            if (parsed.errors or result["truncated"]) and result["overall"] == "ALLOW":
                result["overall"] = "REVIEW"
            if not parsed.errors and not result["truncated"]:
                result["safe_command"] = safe_command(result["findings"])
    except Exception as exc:
        result.update(overall="REVIEW", safe_command=None)
        result["errors"].append(f"Input could not be checked ({type(exc).__name__})")
    result["total_latency_ms"] = round((time.monotonic() - started) * 1000)
    return result
