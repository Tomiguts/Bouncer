import json
import re
import sys
from pathlib import Path
from types import MappingProxyType

PY_SPEC = re.compile(r"([a-zA-Z0-9](?:[\w.-]*[a-zA-Z0-9])?)(?:\[[\w,.-]+\])?"
                     r"((?:(?:===?|~=|[<>]=?|!=)[\w.*+!-]+,?)+)?", re.ASCII)
NPM_SPEC = re.compile(r"((?:@[\w.-]+/)?[a-z0-9][\w.-]*)(?:@([\w.^~*+<>=, |\-]+))?", re.ASCII)

DATA = Path(__file__).with_name("data")
IMPORTS = MappingProxyType(json.loads((DATA / "import_map.json").read_text(encoding="utf-8")))
NODE = frozenset(("assert async_hooks buffer child_process cluster console constants crypto dgram "
                  "diagnostics_channel dns domain events fs http http2 https module net os path "
                  "perf_hooks process punycode querystring readline repl stream string_decoder sys "
                  "timers tls trace_events tty url util v8 vm wasi worker_threads zlib").split())


def normalize(name, eco):
    return re.sub(r"[-_.]+", "-", name.lower()) if eco == "pypi" else name.lower()


def resolve(parsed, limit=25):
    packages = {}
    truncated = False
    for item in parsed.items:
        name = item.name
        if item.imported:
            if item.ecosystem == "pypi":
                name = name.split(".")[0]
                if name in sys.stdlib_module_names:
                    parsed.notes.append("Standard library module skipped: " + name)
                    continue
                if not name:
                    continue
                name = IMPORTS.get(name, name)
            else:
                if name.startswith((".", "/", "node:", "#")):
                    continue
                parts = name.split("/")
                name = "/".join(parts[:2]) if name.startswith("@") else parts[0]
                if name in NODE:
                    continue
        pattern = PY_SPEC if item.ecosystem == "pypi" else NPM_SPEC
        match = pattern.fullmatch(name)
        if (not item.external and (item.ecosystem, normalize(name, item.ecosystem)) not in parsed.non_ascii
                and (not match or match[1] != name)):
            parsed.errors.append("Unsupported package name")
            continue
        key = (item.ecosystem, name if item.external else normalize(name, item.ecosystem))
        if key in packages:
            if packages[key]["version"] != item.version and item.version:
                parsed.errors.append("Conflicting version constraints for " + key[1])
                parsed.uncertain.add(key)
            continue
        if len(packages) >= limit:
            truncated = True
            continue
        packages[key] = dict(ecosystem=key[0], name=key[1], version=item.version,
                             source_hint=item.name if item.imported else None)
    return list(packages.values()), truncated
