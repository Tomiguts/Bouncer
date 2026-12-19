import re
from datetime import date
from types import MappingProxyType


# Withdrawn npm releases disappear from registry version lists. Keep evidence for exact pins.
COMPROMISED = MappingProxyType({
    ("event-stream", "3.3.6"): "GHSA-mh6f-8j2x-4483",
    ("ua-parser-js", "0.7.29"): "GHSA-pjwm-rvh2-c87w",
    ("ua-parser-js", "0.8.0"): "GHSA-pjwm-rvh2-c87w",
    ("ua-parser-js", "1.0.0"): "GHSA-pjwm-rvh2-c87w",
})


def finding(package, info, typo, advisory=None):
    eco = package["ecosystem"]
    reasons = []
    errors = [info["error"]] if info["error"] else []

    def add(code, points, detail, source=eco):
        if code == "UNVERIFIED" and any(r["code"] == code for r in reasons):
            return
        reasons.append(dict(code=code, points=points, detail=detail, source=source))

    if typo:
        detail = f"Resembles {typo['target']} ({typo['method']})"
        if not package["name"].isascii():
            detail += ". This is not a valid package name (non-ASCII characters)."
        add("TYPOSQUAT", 60, detail, "local popularity list")
    if eco == "npm" and (info.get("selected") or info["latest_version"]) == "0.0.1-security":
        add("MALICIOUS", 100, "npm security holding package")
    if eco == "npm":
        version = info.get("selected") or package["version"]
        evidence = COMPROMISED.get((package["name"], version))
        if evidence:
            add("MALICIOUS", 100, f"{evidence} identifies a compromised release ({version})",
                "GitHub Advisory Database")
    if info["exists"] is False:
        add("NOT_FOUND", 100, "Package was not found in the public registry")
    elif info["exists"] is None or errors:
        add("UNVERIFIED", 25, errors[0] if errors else "Registry verification unavailable")
    checked = [eco, "local popularity list"]
    if info["exists"] and "selected" in info and not any(r["code"] == "MALICIOUS" for r in reasons):
        if not info["selected"]:
            errors.append("Could not resolve an installable release")
            add("UNVERIFIED", 25, errors[-1])
        elif advisory is None:
            errors.append("Could not verify this release with OSV")
            add("UNVERIFIED", 25, errors[-1], "OSV")
        else:
            checked.append(f"OSV ({info['selected']})")
            reasons.extend(advisory["reasons"])
            if advisory["error"]:
                errors.append(advisory["error"])
                add("UNVERIFIED", 25, errors[-1], "OSV")
    if info.get("source_only"):
        errors.append("Source distribution requires a build; install hooks are unverified")
        add("UNVERIFIED", 25, errors[-1])
    if info["first_release"]:
        age = (date.today() - date.fromisoformat(info["first_release"])).days
        if age < 7:
            add("VERY_NEW", 35, f"First published {age} days ago")
        elif age < 30:
            add("NEW", 25, f"First published {age} days ago")
    if info["weekly_downloads"] is not None and info["weekly_downloads"] < 100:
        add("LOW_DOWNLOADS", 15, f"{info['weekly_downloads']} downloads last week")
    if info["has_install_scripts"]:
        add("INSTALL_SCRIPTS", 20, "Selected release declares install-time scripts")
    if info["deprecated"]:
        add("DEPRECATED", 15, "Registry marks the project as deprecated or inactive")
    if info["yanked"]:
        add("YANKED", 15, "Selected release is yanked")
    if info["exists"] and not info["repo_url"]:
        add("NO_REPO", 10, "No repository or homepage was declared")
    if not reasons:
        add("OK", 0, "No risk signals in the completed checks")
    score = min(100, sum(r["points"] for r in reasons))
    blocking = any(r["code"] in {"NOT_FOUND", "TYPOSQUAT", "MALICIOUS", "VULN_CRITICAL"}
                   for r in reasons)
    review = any(r["code"] in {"VULN_MODERATE", "INSTALL_SCRIPTS", "LOW_DOWNLOADS"} for r in reasons)
    verdict = "REVIEW" if score >= 25 or review else "ALLOW"
    if score >= 60 and blocking:
        verdict = "BLOCK"
    return dict(**package, score=score, verdict=verdict, reasons=reasons, errors=errors,
                suggestion=None, fixed_version=advisory.get("fixed_version") if advisory else None,
                checked=checked)


def safe_command(findings, metadata, extras=None):
    groups = {}
    for item in findings:
        fixed = item["fixed_version"]
        eco = item["ecosystem"]
        suffix = (extras or {}).get((eco, item["name"]), "")
        if fixed and all(r["code"].startswith("VULN_") for r in item["reasons"]):
            name = item["name"] + suffix
            token = f'"{name}>={fixed}"' if eco == "pypi" else f"{name}@{fixed}"
            groups.setdefault(eco, {})[token] = None
            continue
        name = item["suggestion"] if item["verdict"] == "BLOCK" else item["name"]
        if not name or item["verdict"] == "REVIEW":
            continue
        if name == item["name"] and any(r["code"].startswith("VULN_") for r in item["reasons"]):
            continue
        version = item["version"] if name == item["name"] else None
        selected = metadata[(eco, name, version)]["selected"] if version else None
        name += suffix
        if version:
            if not selected or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.+!_-]*", selected):
                continue
            name += ("@" if eco == "npm" else "==") + selected
        groups.setdefault(eco, {})[name] = None
    return " && ".join(("pip install " if eco == "pypi" else "npm install ") + " ".join(names)
                       for eco, names in groups.items()) or None
