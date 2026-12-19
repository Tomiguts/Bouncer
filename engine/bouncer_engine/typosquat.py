import json
import re
from types import MappingProxyType

from .resolve import DATA, normalize


def skeleton(name):
    return name.replace("0", "o").replace("1", "i").replace("l", "i").replace("rn", "m").replace("vv", "w")


def compact(name):
    return re.sub(r"[-_.]", "", name)


def distance(a, b, limit):
    """Bounded edit distance including adjacent transpositions."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    a, b = a[i:], b[i:]
    if not a or not b:
        return len(a) + len(b)
    if not limit:
        return 1
    remaining = limit - 1
    options = [distance(a[1:], b[1:], remaining)]
    if len(a) >= len(b):
        options.append(distance(a[1:], b, remaining))
    if len(b) >= len(a):
        options.append(distance(a, b[1:], remaining))
    if len(a) >= 2 and a[:2] == b[1::-1]:
        options.append(distance(a[2:], b[2:], remaining))
    return 1 + min(options)


def records(names, eco):
    for name in names:
        name = normalize(name, eco)
        yield name, compact(name), skeleton(name)


RANKS = MappingProxyType({
    eco: tuple(records(json.loads((DATA / f"top_{eco}.json").read_text(encoding="utf-8"))["packages"], eco))
         + (tuple(records(["discord.js"], eco)) if eco == "npm" else ())
    for eco in ("pypi", "npm")
})


KNOWN = MappingProxyType({eco: frozenset(row[0] for row in rows) for eco, rows in RANKS.items()})


def typosquat_of(name, ecosystem, top=None):
    if not isinstance(name, str) or not name or ecosystem not in ("pypi", "npm"):
        return None
    name = normalize(name, ecosystem)
    ranked = RANKS[ecosystem] if top is None else tuple(records(top, ecosystem))
    if any(row[0] == name for row in ranked):
        return None
    short, glyphs = compact(name), skeleton(name)
    stripped = {name.removeprefix(p) for p in ("py-", "node-")}
    stripped.update(name.removesuffix(s) for s in ("-dev", "-python", "-js", "-utils", "-lib", "-selfbot"))
    best = None
    limit = 1 if len(name) < 6 else 2
    for target, compressed, skeleton_target in ranked:
        if short == compressed:
            method, cost = "separator", 1
        elif glyphs == skeleton_target:
            method, cost = "homoglyph", 1
        elif target in stripped:
            method, cost = "affix", 1
        else:
            cost = distance(name, target, limit)
            if cost > limit:
                continue
            method = "edit_distance"
        if best is None or cost < best["distance"]:
            best = dict(target=target, method=method, distance=cost)
            if cost == 1:
                break
    return best
