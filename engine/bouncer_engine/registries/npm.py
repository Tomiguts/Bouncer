from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import requests

from .common import registry


def metadata(data):
    version = data["dist-tags"]["latest"]
    latest = data["versions"][version]
    repo = latest.get("repository") or data.get("repository")
    if isinstance(repo, dict):
        repo = repo.get("url")
    scripts = latest.get("scripts") or {}
    return dict(first_release=(data.get("time", {}).get("created") or "")[:10] or None,
                latest_version=version, release_count=len(data["versions"]),
                deprecated=bool(latest.get("deprecated")), repo_url=repo or latest.get("homepage"),
                has_install_scripts=any(k in scripts for k in ("preinstall", "install", "postinstall")))


def downloads(name, timeout):
    try:
        response = requests.get("https://api.npmjs.org/downloads/point/last-week/" + quote(name, safe=""),
                                timeout=min(float(timeout), 3))
        response.raise_for_status()
        return int(response.json()["downloads"])
    except Exception:
        return None


def check_npm(name: str, timeout: float = 3.0) -> dict:
    with ThreadPoolExecutor(max_workers=2) as pool:
        count = pool.submit(downloads, name, timeout)
        result = registry(name, "npm", "https://registry.npmjs.org/{}", metadata, timeout)
        if result["exists"]:
            result["weekly_downloads"] = count.result()
            if result["weekly_downloads"] is None:
                result["error"] = "npm weekly downloads unavailable"
        return result
