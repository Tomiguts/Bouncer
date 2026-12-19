"""Extract package references without executing user input."""
import json
import re
import shlex
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .resolve import NPM_SPEC, PY_SPEC, normalize
from .typosquat import KNOWN

COMMAND = re.compile(
    r"(?<![\w./-])(?:(?:python3?\s+-m\s+|uv\s+)?pip3?\s+install|"
    r"(?:poetry|uv)\s+add|pipx\s+install|npm\s+(?:i|install|add)|"
    r"(?:yarn|pnpm)\s+add|npx|bunx|uvx)\b"
)
VALUE_FLAGS = frozenset("-i --index-url --extra-index-url -r --requirement -c --constraint "
                        "--registry --prefix --cache-dir --python -f --find-links -e --editable".split())
DISPLAY_FLAGS = frozenset("-q -v --quiet --verbose --no-cache-dir --upgrade -U -y --yes "
                          "--save --save-dev -D --user".split())
STOPWORDS = frozenset("please check it and is safe thanks thank you por favor revisa y es seguro gracias".split())
EXTERNAL_URL = re.compile(r"(?:git\+(?:https?|ssh|git)|git|https?)://\S+", re.I)
INPUT_HEADER = re.compile(r"(?i)^(?:(?:review|check)\s+(?:(?:my|this)\s+)?)?"
                          r"(?:requirements\.txt|package\.json)\s*:\s*")


def command_args(text):
    try:
        words = shlex.split(text, comments=True)
    except ValueError:
        words = [word.strip("\"'") for word in text.split("#", 1)[0].split()]
    for word in words:
        if EXTERNAL_URL.fullmatch(word):
            yield word
            continue
        # Keep punctuation belonging to requirements (extras, bounds and epochs).
        boundary = re.search(r"\?|!(?!=|\d)|\.$|;|,(?![<>=!~]|[\w.,-]*\])", word)
        if boundary:
            word = word[:boundary.start()]
        if word.casefold() in STOPWORDS:
            break
        if word:
            yield word
        if boundary:
            break


def plain_question(text):
    match = re.fullmatch(r"(?:should I install|I want to install|install|check)\s+(.+?)\??"
                         r"|is\s+(.+?)\s+(?:safe|ok)\??|can I use\s+(.+?)\??|(.+?)\s+safe\?",
                         text, re.I)
    if not match:
        return None
    names = re.split(r"\s*,\s*|\s+and\s+", next(g for g in match.groups() if g), flags=re.I)
    choices = {}
    anchors = set()
    for raw in names:
        name = raw.lower()
        token = NPM_SPEC.fullmatch(name)
        if not token or token[1] != name or name in STOPWORDS:
            return None
        ecos = {eco for eco in KNOWN if normalize(name, eco) in KNOWN[eco]}
        if not match[1] and not ecos:
            return None
        if name.startswith("@"):
            ecos = {"npm"}
        choices[name] = ecos
        if len(ecos) == 1:
            anchors.update(ecos)
    out = Parsed("command")
    for name, ecos in choices.items():
        if len(ecos) != 1:
            ecos = anchors if len(anchors) == 1 else {"pypi", "npm"}
        if len(ecos) > 1:
            out.alternatives.append(tuple((eco, normalize(name, eco), None) for eco in sorted(ecos)))
        for eco in sorted(ecos):
            spec(out, name, eco)
    return out


@dataclass(frozen=True)
class Candidate:
    name: str
    ecosystem: str
    version: str | None = None
    imported: bool = False
    external: bool = False


@dataclass
class Parsed:
    kind: str = "unknown"
    items: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    alternatives: list = field(default_factory=list)
    uncertain: set = field(default_factory=set)
    invalid_versions: set = field(default_factory=set)
    external: set = field(default_factory=set)


def version_parts(token, eco):
    if eco == "pypi":
        return re.fullmatch(r"([\w.-]+(?:\[[\w,.-]+\])?)\s*((?:[<>=]|[!~]=).*)", token, re.ASCII)
    return re.fullmatch(r"((?:@[\w.-]+/)?[\w.-]+)@(.*)", token, re.ASCII)


def spec(out, token, eco):
    if EXTERNAL_URL.fullmatch(token):
        try:
            url = urlsplit(token)
            if url.hostname:
                label = f"{url.scheme}://{url.hostname}{url.path}"
                out.items.append(Candidate(label, eco, external=True))
                out.external.add((eco, label))
                return
        except ValueError:
            pass
        out.errors.append("Direct URL dependency was not verified")
        return
    pattern = PY_SPEC if eco == "pypi" else NPM_SPEC
    match = pattern.fullmatch(token)
    if match:
        out.items.append(Candidate(match[1], eco, match[2]))
    else:
        parts = version_parts(token, eco)
        base = pattern.fullmatch(parts[1]) if parts else None
        if base:
            out.items.append(Candidate(base[1], eco, parts[2]))
            out.invalid_versions.add((eco, base[1]))
        else:
            out.errors.append("Unsupported package specification")


def command(out, cmd, args):
    start, errors = len(out.items), len(out.errors)
    runner = cmd in ("uvx", "npx", "bunx")
    eco = "npm" if cmd.split()[0] in ("npm", "npx", "bunx", "yarn", "pnpm") else "pypi"
    skip = False
    for token in args:
        if skip:
            skip = False
        elif token in VALUE_FLAGS:
            skip = True
            out.errors.append("External install option was not evaluated")
        elif token.startswith("-"):
            if token not in DISPLAY_FLAGS:
                out.errors.append("Unsupported install option")
        else:
            spec(out, token, eco)
            if runner:
                break
    if len(out.errors) != errors:
        out.uncertain.update((eco, item.name) for item in out.items[start:])


def parse(text):
    out = Parsed()
    if not isinstance(text, str) or not text.strip():
        return out
    text = text.strip()
    header = INPUT_HEADER.match(text)
    if header:
        text = text[header.end():]
    fenced = re.fullmatch(r"\x60\x60\x60[\w.-]*[ \t]*\r?\n(.*?)\r?\n\x60\x60\x60", text, re.S)
    if fenced:
        text = fenced[1].strip()
    if not COMMAND.search(text):
        question = plain_question(text)
        if question:
            return question
    if re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/?", text):
        return Parsed("github_repo", errors=["Repository contents were not checked"])
    if text.startswith("{"):
        data = json.loads(text)
        if not isinstance(data, dict):
            return out
        if "mcpServers" in data:
            out.kind = "mcp_config"
            for server in data["mcpServers"].values():
                if any(re.search("secret|token|password|key", k, re.I) for k in server.get("env", {})):
                    out.errors.append("MCP config references a secret environment variable")
                if server.get("command") in ("npx", "uvx", "bunx"):
                    command(out, server["command"], server.get("args", []))
            return out
        out.kind = "manifest"
        for key in ("dependencies", "devDependencies"):
            deps = data.get(key, {})
            if not isinstance(deps, dict):
                out.errors.append(f"Expected an object for {key}")
                continue
            for name, version in deps.items():
                if not isinstance(version, str):
                    out.errors.append(f"Expected a version string for {name}")
                    continue
                spec(out, name + "@" + version, "npm")
        return out
    if re.search(r"(?m)^\[(project|tool\.poetry(?:\.dependencies)?)\]", text):
        out.kind = "manifest"
        try:
            import tomllib
        except ImportError:
            out.errors.append("TOML parsing requires Python 3.11 or newer")
            return out
        doc = tomllib.loads(text)
        for dep in doc.get("project", {}).get("dependencies", []):
            spec(out, dep.replace(" ", ""), "pypi")
        for name, constraint in doc.get("tool", {}).get("poetry", {}).get("dependencies", {}).items():
            if name != "python":
                v = constraint if isinstance(constraint, str) else constraint.get("version", "*")
                if isinstance(v, str) and re.fullmatch(r"[\w.^~*+,<>=!-]+", v, re.ASCII):
                    out.items.append(Candidate(name, "pypi", None if v == "*" else v))
                else:
                    out.errors.append("Unsupported Poetry version constraint")
        return out
    kinds = set()
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "//", "\x60\x60\x60")):
            continue
        match = COMMAND.search(line)
        if match and not line.startswith(("import ", "from ", "'", '"', "print(")):
            kinds.add("command")
            segments = re.split(r"&&|\|\||\|", line[match.start():].partition(";")[0])
            for segment in segments:
                segment = segment.strip()
                cmd = COMMAND.match(segment)
                if cmd:
                    command(out, cmd[0], command_args(segment[cmd.end():]))
                else:
                    out.errors.append("Additional shell segment was not checked")
            continue
        js = re.findall(r"""(?:\bfrom\s+|\brequire\s*\(\s*|\bimport\s*(?:\(\s*)?)['"]([^'"]+)['"]""", line)
        if js:
            kinds.add("code")
            out.items.extend(Candidate(n, "npm", imported=True) for n in js)
        elif line.startswith(("from ", "import ")):
            kinds.add("code")
            if line.startswith("from "):
                names = [line.split()[1]]
            else:
                names = [n.strip().split()[0] for n in line[7:].split("#")[0].split(",") if n.strip()]
            out.items.extend(Candidate(n, "pypi", imported=True) for n in names)
        else:
            line = re.sub(r"(?:^|(?<=\s))[\w.-]+\s*@\s*(?=(?:git\+)?(?:git|https?|ssh)://)",
                          "", line, flags=re.I)
            dep, marker, _ = line.split("#")[0].partition(";")
            dep = re.sub(r"\s*(==|!=|~=|<=|>=|<|>|,)\s*", r"\1", dep.strip())
            tokens = dep.split()
            valid = all(EXTERNAL_URL.fullmatch(t) or PY_SPEC.fullmatch(t) or version_parts(t, "pypi")
                        for t in tokens)
            evidence = header or len(tokens) == 1 or any(
                EXTERNAL_URL.fullmatch(t) or version_parts(t, "pypi") or normalize(t, "pypi") in KNOWN["pypi"]
                for t in tokens
            )
            if "command" not in kinds and tokens and valid and evidence:
                kinds.add("manifest")
                if marker:
                    out.errors.append("Conditional requirement was not evaluated")
                else:
                    for token in tokens:
                        spec(out, token, "pypi")
    out.kind = kinds.pop() if len(kinds) == 1 else ("mixed" if kinds else "unknown")
    return out
