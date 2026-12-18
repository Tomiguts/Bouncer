"""Look up advisories only for concrete releases selected from registry metadata."""
import time
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import quote

import requests

BASE = "https://api.osv.dev/v1"


def fetch_all(jobs, deadline):
    pool = ThreadPoolExecutor(max_workers=12)
    try:
        pending = {}
        for key, (call, args, kwargs) in jobs.items():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            pending[key] = pool.submit(call, *args, **kwargs, timeout=min(3, remaining))
        if pending:
            wait(pending.values(), timeout=max(0, deadline - time.monotonic()))
        bodies = {}
        for key, task in pending.items():
            if task.done():
                try:
                    response = task.result()
                    response.raise_for_status()
                    bodies[key] = response.json()
                except (requests.RequestException, ValueError):
                    pass
        return bodies
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def scan(metadata, deadline):
    entries = [(key, info["selected"]) for key, info in metadata.items()
               if info.get("selected")]
    results = {}
    if not entries:
        return results
    queries = [dict(package=dict(name=key[1], ecosystem="PyPI" if key[0] == "pypi" else "npm"),
                    version=version) for key, version in entries]
    response = fetch_all({"batch": (requests.post, (BASE + "/querybatch",),
                                    {"json": {"queries": queries}})}, deadline).get("batch")
    rows = response.get("results") if isinstance(response, dict) else None
    if not isinstance(rows, list) or len(rows) != len(entries):
        return results
    by_key = {}
    jobs = {}
    for (key, version), row in zip(entries, rows):
        if not isinstance(row, dict):
            continue
        vulns = row.get("vulns", [])
        if not isinstance(vulns, list) or not all(isinstance(v, dict) and isinstance(v.get("id"), str)
                                                   and v["id"] for v in vulns):
            continue
        ids = list(dict.fromkeys(v["id"] for v in vulns))
        by_key[key] = ids
        results[key] = dict(reasons=[], error="Incomplete OSV results" if row.get("next_page_token") else None)
        for advisory in ids:
            if not advisory.startswith("MAL-"):
                jobs[advisory] = (requests.get, (BASE + "/vulns/" + quote(advisory, safe=""),), {})
    details = fetch_all(jobs, deadline)
    for key, ids in by_key.items():
        seen = set()
        missing = set()
        for advisory in ids:
            if advisory.startswith("MAL-"):
                code, points = "MALICIOUS", 100
            else:
                detail = details.get(advisory)
                if not isinstance(detail, dict) or detail.get("id") != advisory:
                    missing.add(advisory)
                    continue
                if detail.get("withdrawn"):
                    continue
                aliases = {advisory, *detail.get("aliases", [])}
                duplicate = seen.intersection(aliases)
                seen.update(aliases)
                if duplicate:
                    continue
                critical = (detail.get("database_specific") or {}).get("severity") == "CRITICAL"
                code, points = ("VULN_CRITICAL", 30) if critical else ("VULN_MODERATE", 15)
            version = metadata[key]["selected"]
            results[key]["reasons"].append(dict(code=code, points=points, source="OSV",
                detail=f"{advisory} affects {key[1]} {version}"))
        if missing - seen:
            results[key]["error"] = "OSV advisory details unavailable"
    return results
