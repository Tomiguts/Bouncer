from .common import registry


def metadata(data):
    info = data["info"]
    version = info["version"]
    releases = data["releases"]
    dates = [f["upload_time"][:10] for files in releases.values() for f in files if f.get("upload_time")]
    urls = {k.lower(): v for k, v in (info.get("project_urls") or {}).items()}
    repo = next((urls[k] for k in ("source", "source code", "repository", "github", "homepage")
                 if urls.get(k)), info.get("home_page"))
    return dict(first_release=min(dates, default=None), latest_version=version,
                release_count=len(releases), yanked=bool(info.get("yanked")), repo_url=repo,
                deprecated="Development Status :: 7 - Inactive" in (info.get("classifiers") or []))


def check_pypi(name: str, timeout: float = 3.0) -> dict:
    return registry(name, "pypi", "https://pypi.org/pypi/{}/json", metadata, timeout)
