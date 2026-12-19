from .common import registry
from ..versions import python_files, select_release, usable_artifacts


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


def release_info(name, rule, timeout):
    def unpack(data):
        info = metadata(data)
        releases = {}
        for version, files in data["releases"].items():
            eligible = python_files(files)
            if not rule or version != rule.removeprefix("=="):
                eligible = [f for f in eligible if not f.get("yanked")]
            if eligible:
                releases[version] = eligible
        version = select_release(releases, rule, "pypi", info["latest_version"])
        info["available_versions"] = frozenset(releases)
        info["selected"] = version
        if version:
            files = usable_artifacts(releases[version])
            if not files:
                info["selected"] = None
                return info
            info["yanked"] = all(f.get("yanked") for f in files)
            # The hosted scanner's supported tags do not describe the user's machine.
            info["source_only"] = not any(
                f.get("packagetype") == "bdist_wheel" for f in data["releases"][version]
            )
        return info
    return registry(name, "pypi", "https://pypi.org/pypi/{}/json", unpack, timeout)
