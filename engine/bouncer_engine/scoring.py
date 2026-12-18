import re
from datetime import date


def finding(package, info, typo, advisory=None):
    eco = package["ecosystem"]
    reasons = []
    errors = [info["error"]] if info["error"] else []

    def add(code, points, detail, source=eco):
        reasons.append(dict(code=code, points=points, detail=detail, source=source))

    if typo:
        add("TYPOSQUAT", 60, f"Resembles {typo['target']} ({typo['method']})", "local popularity list")
    if info["exists"] is False:
        add("NOT_FOUND", 100, "Package was not found in the public registry")
    elif info["exists"] is None or errors:
        add("UNVERIFIED", 25, errors[0] if errors else "Registry verification unavailable")
    checked = [eco, "local popularity list"]
    if info["exists"] and "selected" in info:
        if not info["selected"]:
            errors.append("Could not resolve an installable release")
            add("UNVERIFIED", 25, errors[-1])
        elif advisory is None:
            errors.append("OSV version lookup unavailable")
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
    verdict = "BLOCK" if score >= 60 else "REVIEW" if score >= 25 else "ALLOW"
    return dict(**package, score=score, verdict=verdict, reasons=reasons, errors=errors,
                suggestion=None, fixed_version=None, checked=checked)


def safe_command(findings, metadata):
    groups = {}
    for item in findings:
        name = item["suggestion"] if item["verdict"] == "BLOCK" else item["name"]
        if not name or item["verdict"] == "REVIEW":
            continue
        if any(r["code"].startswith("VULN_") for r in item["reasons"]):
            continue
        eco = item["ecosystem"]
        version = item["version"] if name == item["name"] else None
        if version:
            selected = metadata[(eco, name, version)]["selected"]
            if not selected or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.+!_-]*", selected):
                continue
            name += ("@" if eco == "npm" else "==") + selected
        groups.setdefault(eco, {})[name] = None
    return " && ".join(("pip install " if eco == "pypi" else "npm install ") + " ".join(names)
                       for eco, names in groups.items()) or None
