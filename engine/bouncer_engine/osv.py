"""Look up advisories only for concrete releases selected from registry metadata."""
import time
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import quote

import requests

from .resolve import normalize
from .versions import release_order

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


def batch_rows(entries, deadline):
    if not entries:
        return []
    queries = [dict(package=dict(name=key[1], ecosystem="PyPI" if key[0] == "pypi" else "npm"),
                    version=version) for key, version in entries]
    response = fetch_all({"batch": (requests.post, (BASE + "/querybatch",),
                                    {"json": {"queries": queries}})}, deadline).get("batch")
    rows = response.get("results") if isinstance(response, dict) else None
    if not isinstance(rows, list) or len(rows) != len(entries):
        return []
    return rows


def affected_records(detail, key):
    eco, name, _ = key
    ecosystem = "PyPI" if eco == "pypi" else "npm"
    for affected in detail.get("affected", []):
        package = affected.get("package", {})
        if package.get("ecosystem") != ecosystem or normalize(package.get("name", ""), eco) != name:
            continue
        yield affected


def fixed_boundaries(records):
    for record in records:
        for interval in record.get("ranges", []):
            if interval.get("type") in ("SEMVER", "ECOSYSTEM"):
                for event in interval.get("events", []):
                    if isinstance(event.get("fixed"), str):
                        yield event["fixed"]


def simple_fix_floor(records, eco, installed):
    """Prove the common fix locally for uninterrupted affected intervals."""
    floors = []
    for record in records:
        ranges = record.get("ranges", [])
        if not ranges:
            return None
        for interval in ranges:
            events = interval.get("events", [])
            if interval.get("type") not in ("SEMVER", "ECOSYSTEM") or len(events) != 2:
                return None
            start = events[0].get("introduced")
            end = release_order(events[1].get("fixed"), eco)
            begin = release_order(start, eco)
            if start != "0" and (begin is None or begin > installed):
                return None
            if end is None or end <= installed:
                return None
            floors.append(end)
    return max(floors, default=None)


def scan(metadata, deadline):
    entries = [(key, info["selected"]) for key, info in metadata.items()
               if info.get("selected")]
    results = {}
    rows = batch_rows(entries, deadline)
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
    candidates = []
    for key, ids in by_key.items():
        seen = set()
        missing = set()
        fixes = set()
        floors = []
        listed = set()
        installed = release_order(metadata[key]["selected"], key[0])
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
                records = list(affected_records(detail, key))
                fixes.update(fixed_boundaries(records))
                aliases = {advisory, *detail.get("aliases", [])}
                duplicate = seen.intersection(aliases)
                seen.update(aliases)
                if installed is not None:
                    floors.append(simple_fix_floor(records, key[0], installed))
                    for record in records:
                        listed.update(record.get("versions", []))
                if duplicate:
                    continue
                critical = (detail.get("database_specific") or {}).get("severity") == "CRITICAL"
                code, points = ("VULN_CRITICAL", 30) if critical else ("VULN_MODERATE", 15)
            version = metadata[key]["selected"]
            results[key]["reasons"].append(dict(code=code, points=points, source="OSV",
                detail=f"{advisory} affects {key[1]} {version}"))
        if missing - seen:
            results[key]["error"] = "OSV advisory details unavailable"
        if results[key]["error"] or any(i.startswith("MAL-") for i in ids):
            continue
        available = fixes.intersection(metadata[key]["available_versions"])
        ordered = []
        for version in available:
            order = release_order(version, key[0])
            if installed is not None and order is not None and order > installed:
                ordered.append((order, version))
        if floors and None not in floors:
            floor = max(floors)
            for order, version in sorted(ordered):
                if order >= floor and version not in listed:
                    results[key]["fixed_version"] = version
                    break
        else:
            candidates.extend((key, version) for _, version in sorted(ordered))

    # A fix boundary for one advisory can still be vulnerable to another.
    for (key, version), row in zip(candidates, batch_rows(candidates, deadline)):
        if isinstance(row, dict) and not row.get("next_page_token") and row.get("vulns", []) == []:
            results[key].setdefault("fixed_version", version)
    return results
