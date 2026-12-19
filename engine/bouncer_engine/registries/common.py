import time
from urllib.parse import quote

import requests


def empty(name, ecosystem):
    return dict(name=name, ecosystem=ecosystem, exists=None, first_release=None,
                latest_version=None, release_count=None, deprecated=False, yanked=False,
                has_install_scripts=None, repo_url=None, weekly_downloads=None, error=None)


def registry(name, ecosystem, base, unpack, timeout):
    result = empty(name, ecosystem)
    try:
        if not name or name in (".", ".."):
            raise ValueError("Invalid package name")
        url = base.format(quote(name, safe=""))
        deadline = time.monotonic() + min(float(timeout), 3)
        for attempt in range(2):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise requests.Timeout()
            try:
                response = requests.get(url, timeout=remaining / (2 - attempt), allow_redirects=False)
            except (requests.Timeout, requests.ConnectionError):
                if attempt:
                    raise
                continue
            if response.status_code != 429 and response.status_code < 500:
                break
        if response.status_code == 404:
            result["exists"] = False
        elif response.status_code == 200:
            data = response.json()
            result.update(unpack(data))
            result["exists"] = True
        else:
            result["error"] = f"Could not verify {ecosystem} package (HTTP {response.status_code})"
    except Exception as exc:
        result["error"] = f"Could not verify {ecosystem} package ({type(exc).__name__})"
    return result
