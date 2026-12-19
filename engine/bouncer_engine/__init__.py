import math
import time
from concurrent.futures import ThreadPoolExecutor, wait
from copy import deepcopy
from hashlib import sha256
from threading import Lock

from .parsers import parse
from . import osv
from .registries.npm import release_info as npm_release
from .registries.pypi import release_info as pypi_release
from .registries.common import empty
from .resolve import normalize, resolve
from .scoring import finding, safe_command
from .typosquat import KNOWN, typosquat_of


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
    return _check(text, budget_s, 25)


def _input_fits(text):
    if not isinstance(text, str) or len(text) > 2 * 1024 * 1024:
        return False
    size = len(text.encode("utf-8", errors="replace"))
    if size <= 20480:
        return True
    if size > 2 * 1024 * 1024:
        return False
    # Large lockfiles have a separate bounded path; never run prose regexes on them.
    prefix = text.lstrip().removeprefix("@bouncer ").lstrip()[:1024]
    return (prefix.startswith("{") and '"lockfileVersion"' in prefix) or "[[package]]" in prefix


def _check(text, budget_s, limit):
    started = time.monotonic()
    result = dict(overall="EMPTY", findings=[], input_kind="unknown", errors=[], phantoms=[], total_latency_ms=0,
                  safe_command=None, truncated=False, model=None, llm_latency_ms=None)
    try:
        if not _input_fits(text):
            result.update(overall="REVIEW", errors=["Paste a smaller package list (up to 20 KiB)"])
            return result
        if not math.isfinite(budget_s):
            raise ValueError("Expected a finite time budget")
        parsed = parse(text)
        limit = 50 if parsed.lockfile else limit
        packages, result["truncated"] = resolve(parsed, limit)
        if result["truncated"]:
            parsed.errors.append(f"Checked first {limit} packages. Paste the rest separately.")
        result.update(input_kind=parsed.kind)
        matches = {}
        keys = {(p["ecosystem"], p["name"], p["version"]): None for p in packages}
        for p in packages:
            key = p["ecosystem"], p["name"], p["version"]
            matches[key] = None if key[:2] in parsed.external | parsed.non_ascii else typosquat_of(p["name"], p["ecosystem"])
            if key[:2] in parsed.lookalikes:
                matches[key] = dict(target=parsed.lookalikes[key[:2]], method="homoglyph", distance=1)
            if matches[key] and len(keys) < limit:
                target = matches[key]["target"]
                if key[:2] not in parsed.non_ascii or target in KNOWN[key[0]]:
                    keys[(key[0], target, None)] = None
        invalid = {(eco, normalize(name, eco)) for eco, name in parsed.invalid_versions}
        uncertain = {(eco, normalize(name, eco)) for eco, name in parsed.uncertain}
        skip = invalid | parsed.external | uncertain | parsed.non_ascii
        pending = [key for key in keys if key[:2] not in skip]
        metadata = {}
        for offset in range(0, len(pending), 25):
            metadata.update(lookups(pending[offset:offset + 25], started + budget_s))
        for key in keys:
            if key[:2] in parsed.non_ascii:
                info = empty(key[1], key[0])
                info["error"] = "not a valid package name (non-ASCII characters)"
                metadata[key] = info
            elif key[:2] in uncertain:
                info = empty(key[1], key[0])
                info["error"] = next((e for e in parsed.errors if e.startswith("Custom index")),
                                     "Package source or release selection is ambiguous")
                matches[key] = None
                metadata[key] = info
            elif key[:2] in parsed.external:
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
        advisories = {}
        for offset in range(0, len(pending), 25):
            batch = {key: metadata[key] for key in pending[offset:offset + 25]}
            advisories.update(osv.scan(batch, started + budget_s))
        verdicts = {}
        for p in packages:
            key = p["ecosystem"], p["name"], p["version"]
            if key in excluded:
                continue
            match = matches[key]
            item = finding(p, metadata[key], match, advisories.get(key))
            if parsed.notes:
                item["checked"].extend(parsed.notes)
            if match and (key[0], match["target"], None) in metadata:
                target = match["target"]
                replacement = dict(p, name=target, version=None)
                target_key = (key[0], target, None)
                candidate = finding(replacement, metadata[target_key], None, advisories.get(target_key))
                if not candidate["errors"] and all(
                        r["code"] in {"OK", "DEPRECATED", "NO_REPO", "LOW_DOWNLOADS"}
                        for r in candidate["reasons"]):
                    item["suggestion"] = target
                    for reason in item["reasons"]:
                        if reason["code"] == "TYPOSQUAT":
                            description = f"Resembles {target} ({match['method']})"
                            reason["detail"] = reason["detail"].replace(
                                description, f"Did you mean {target}? ({match['method']})", 1
                            )
            if metadata[key]["exists"] is False and key[1] not in result["phantoms"]:
                result["phantoms"].append(key[1])
            result["findings"].append(item)
            verdicts[key] = item["verdict"]
            result["errors"].extend(f"{key[1]}: {e}" for e in item["errors"])
        levels = ("EMPTY", "ALLOW", "REVIEW", "BLOCK")
        if packages:
            for group in ambiguous:
                alternatives = [verdicts.pop(k, "REVIEW") for k in group]
                verdicts[next(iter(group))] = "BLOCK" if all(v == "BLOCK" for v in alternatives) else "REVIEW"
            result["overall"] = max(verdicts.values(), default="REVIEW", key=levels.index)
            if (parsed.errors or result["truncated"]) and result["overall"] == "ALLOW":
                result["overall"] = "REVIEW"
            if not (parsed.errors or result["truncated"]):
                result["safe_command"] = safe_command(result["findings"], metadata, parsed.extras)
        elif parsed.errors:
            result["overall"] = "REVIEW"
        result["errors"][:0] = parsed.errors
        if parsed.blocked:
            result.update(overall="BLOCK", safe_command=None)
        if not packages and not parsed.errors:
            message = "Paste an install command or a package list"
            if parsed.notes:
                message = ("Only standard library modules, nothing to install"
                           if parsed.kind == "code" else parsed.notes[0])
            result["errors"].append(message)
    except Exception as exc:
        result.update(overall="REVIEW", safe_command=None)
        result["errors"].append(f"Input could not be checked ({type(exc).__name__})")
    result["total_latency_ms"] = round((time.monotonic() - started) * 1000)
    return result


class CheckSession:
    """Caller-owned last result. Create one instance per sender."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = Lock()
        self._last = None
        self._digest = None
        self._expires = 0

    def check(self, text, budget_s=10.0):
        if not _input_fits(text):
            return check(text, budget_s)
        command = text.strip().removeprefix("@bouncer ").strip().casefold()
        digest = sha256(text.encode("utf-8", errors="surrogatepass")).digest()
        with self._lock:
            active = self._last is not None and self._clock() < self._expires
            followup = command in {"details", "why", "safe", "explain"}
            if active and (followup or self._digest == digest):
                result = deepcopy(self._last)
                result["total_latency_ms"] = 0
                return result
            if followup:
                return check("details", budget_s)
            result = _check(text, budget_s, 50)
            if result["findings"] or result["overall"] == "BLOCK":
                self._digest = digest
                self._expires = self._clock() + 600
                self._last = deepcopy(result)
            return result
