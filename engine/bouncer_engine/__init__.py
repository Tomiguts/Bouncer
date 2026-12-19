import math
import time
from concurrent.futures import ThreadPoolExecutor, wait

from .parsers import parse
from . import osv
from .registries.npm import release_info as npm_release
from .registries.pypi import release_info as pypi_release
from .registries.common import empty
from .resolve import normalize, resolve
from .scoring import finding, safe_command
from .typosquat import typosquat_of


def lookups(keys, deadline):
    pool = ThreadPoolExecutor(max_workers=25)
    pending = {}
    try:
        for key in keys:
            eco, name, rule = key
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            client = pypi_release if eco == "pypi" else npm_release
            pending[key] = pool.submit(client, name, rule, min(3, remaining))
        if pending:
            wait(pending.values(), timeout=max(0, deadline - time.monotonic()))
        results = {}
        for key in keys:
            eco, name, _ = key
            info = empty(name, eco)
            info["error"] = "Registry verification exceeded the time budget"
            task = pending.get(key)
            if task and task.done():
                try:
                    info = task.result()
                except Exception as exc:
                    info["error"] = f"Registry verification failed ({type(exc).__name__})"
            results[key] = info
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
        result.update(input_kind=parsed.kind)
        matches = {}
        keys = {(p["ecosystem"], p["name"], p["version"]): None for p in packages}
        for p in packages:
            key = p["ecosystem"], p["name"], p["version"]
            matches[key] = None if key[:2] in parsed.external else typosquat_of(p["name"], p["ecosystem"])
            if matches[key] and len(keys) < 25:
                keys[(key[0], matches[key]["target"], None)] = None
        invalid = {(eco, normalize(name, eco)) for eco, name in parsed.invalid_versions}
        metadata = lookups([key for key in keys if key[:2] not in invalid | parsed.external], started + budget_s)
        uncertain = {(eco, normalize(name, eco)) for eco, name in parsed.uncertain}
        for key in metadata:
            if key[:2] in uncertain:
                info = empty(key[1], key[0])
                info["error"] = "Package source or release selection is ambiguous"
                metadata[key] = info
        for key in keys:
            if key[:2] in parsed.external:
                info = empty(key[1], key[0])
                info["error"] = "Installs from an external source"
                metadata[key] = info
            elif key[:2] in invalid:
                info = empty(key[1], key[0])
                info["error"] = "Invalid version constraint; requested version could not be verified"
                metadata[key] = info
        excluded = set()
        ambiguous = []
        for group in parsed.alternatives:
            possible = {k for k in group if k not in metadata or metadata[k]["exists"] is not False}
            if possible:
                excluded.update(set(group) - possible)
            if len(possible) > 1:
                ambiguous.append(possible)
                parsed.errors.append("Specify pip or npm for " + group[0][1])
            for k in possible:
                if k in metadata and metadata[k]["exists"] is None:
                    matches[k] = None
        advisories = osv.scan(metadata, started + budget_s)
        verdicts = {}
        incomplete = False
        for p in packages:
            key = p["ecosystem"], p["name"], p["version"]
            if key in excluded:
                continue
            match = matches[key]
            item = finding(p, metadata[key], match, advisories.get(key))
            if match and (key[0], match["target"], None) in metadata:
                target = match["target"]
                replacement = dict(p, name=target, version=None)
                target_key = (key[0], target, None)
                candidate = finding(replacement, metadata[target_key], None, advisories.get(target_key))
                if candidate["verdict"] == "ALLOW" and not any(
                        r["code"].startswith("VULN_") for r in candidate["reasons"]):
                    item["suggestion"] = target
            if metadata[key]["exists"] is False and key[1] not in result["phantoms"]:
                result["phantoms"].append(key[1])
            result["findings"].append(item)
            verdicts[key] = item["verdict"]
            incomplete |= bool(item["errors"]) and key[:2] not in parsed.external
            result["errors"].extend(f"{key[1]}: {e}" for e in item["errors"])
        levels = ("EMPTY", "ALLOW", "REVIEW", "BLOCK")
        if packages:
            for group in ambiguous:
                alternatives = [verdicts.pop(k, "REVIEW") for k in group]
                verdicts[next(iter(group))] = "BLOCK" if all(v == "BLOCK" for v in alternatives) else "REVIEW"
            result["overall"] = max(verdicts.values(), default="REVIEW", key=levels.index)
            if (parsed.errors or result["truncated"]) and result["overall"] == "ALLOW":
                result["overall"] = "REVIEW"
            if not (parsed.errors or incomplete or result["truncated"]):
                result["safe_command"] = safe_command(result["findings"], metadata)
        elif parsed.errors:
            result["overall"] = "REVIEW"
        result["errors"][:0] = parsed.errors
    except Exception as exc:
        result.update(overall="REVIEW", safe_command=None)
        result["errors"].append(f"Input could not be checked ({type(exc).__name__})")
    result["total_latency_ms"] = round((time.monotonic() - started) * 1000)
    return result
