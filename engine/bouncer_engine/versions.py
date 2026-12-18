"""Resolve common registry constraints. Unsupported constraints stay unverified."""
import re
import sys
import sysconfig
from itertools import zip_longest


def numeric(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,7}", value):
        return tuple(int(part) for part in value.split("."))
    return None


def compare(left, right):
    pairs = zip_longest(left, right, fillvalue=0)
    return next(((a > b) - (a < b) for a, b in pairs if a != b), 0)


def matches(version, rule, eco):
    if not rule or rule == "*":
        return True
    for clause in re.split(r"\s*,\s*|\s+(?=[~^<>=])", rule.strip()):
        m = re.fullmatch(r"(==|!=|~=|>=|<=|>|<|=|\^|~)?(\d+(?:\.\d+)*)(\.\*)?", clause)
        if not m:
            return False
        op, raw, wildcard = m.groups()
        target = numeric(raw)
        if target is None:
            return False
        delta = compare(version, target)
        if wildcard or (eco == "npm" and not op and len(target) < 3):
            same = version[:len(target)] == target
            ok = (not same if op == "!=" else same) if op in (None, "==", "!=") else False
        elif op in ("~=", "^", "~"):
            if op == "^":
                index = next((i for i, n in enumerate(target) if n), len(target)-1)
            else:
                index = max(0, len(target)-2) if op == "~=" else min(1, len(target)-1)
            upper = target[:index] + (target[index]+1,)
            ok = delta >= 0 and compare(version, upper) < 0
        else:
            ok = {None: delta == 0, "=": delta == 0, "==": delta == 0, "!=": delta != 0,
                  ">=": delta >= 0, "<=": delta <= 0, ">": delta > 0, "<": delta < 0}[op]
        if not ok:
            return False
    return True


def select_release(versions, rule, eco, latest, tags=None):
    if eco == "npm" and rule in (tags or {}):
        return tags[rule] if tags[rule] in versions else None
    exact = rule or ""
    if eco == "pypi" and exact.startswith("==") and "*" not in exact:
        exact = exact.removeprefix("==")
    if exact in versions and (eco == "pypi" or len(exact.split(".")) >= 3):
        return exact
    if eco == "npm" and not rule:
        return latest if latest in versions else None
    if eco == "pypi" and not rule and latest in versions and not re.search(r"(?:a|b|rc|dev)\d", latest):
        return latest
    candidates = [(numeric(v), v) for v in versions if numeric(v) is not None]
    if eco == "npm" and latest in versions and numeric(latest) and matches(numeric(latest), rule, eco):
        return latest
    best, selected = max(((n, v) for n, v in candidates if matches(n, rule, eco)), default=((), None))
    if eco == "pypi":
        for v in versions:
            if "!" in v:
                return None
            suffix = re.match(r"^(\d+(?:\.\d+)*)(?:[.\-]?(?:post|rev|r)\d+|\+)", v)
            if suffix:
                release = numeric(suffix[1])
                if release and compare(release, best) >= 0 and matches(release, rule, eco):
                    return None
    return selected


def python_files(files):
    return [f for f in files if matches(sys.version_info[:3], f.get("requires_python"), "pypi")]


def usable_artifacts(files):
    """Accept source builds or wheels with proven interpreter and platform tags."""
    major, minor = sys.version_info[:2]
    cp = f"cp{major}{minor}"
    native = sysconfig.get_platform().replace("-", "_").replace(".", "_")
    usable = []
    for f in files:
        if f.get("packagetype") == "sdist":
            usable.append(f)
            continue
        parts = f.get("filename", "").removesuffix(".whl").rsplit("-", 3)
        if len(parts) != 4:
            continue
        _, interpreter, abi, platform = parts
        for tag in interpreter.split("."):
            pure = tag in (f"py{major}", f"py{major}{minor}") and abi == "none"
            cpython = sys.implementation.name == "cpython" and (
                (tag == cp and abi in (cp, "abi3", "none")) or
                (abi == "abi3" and re.fullmatch(r"cp3\d+", tag) and int(tag[3:]) <= minor))
            if (pure or cpython) and {native, "any"}.intersection(platform.split(".")):
                usable.append(f)
                break
    return usable
