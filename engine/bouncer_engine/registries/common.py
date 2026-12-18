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
        response = requests.get(url, timeout=min(float(timeout), 3), allow_redirects=False)
        if response.status_code == 404:
            result["exists"] = False
        elif response.status_code == 200:
            data = response.json()
            result.update(unpack(data))
            result["exists"] = True
        else:
            result["error"] = f"{ecosystem} returned HTTP {response.status_code}"
    except Exception as exc:
        result["error"] = f"{ecosystem} lookup failed ({type(exc).__name__})"
    return result
