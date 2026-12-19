"""Extract package references without executing user input."""
import json
import re
import shlex
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .resolve import NPM_SPEC, PY_SPEC, normalize
from .typosquat import KNOWN

COMMAND = re.compile(
    r"(?<![\w./-])(?:(?:(?:python3?|py)\s+-m\s+|uv\s+)?pip3?\s+install|"
    r"(?:poetry|uv|pdm)\s+add|(?:pipx|pipenv)\s+install|npm\s+(?:i|install|add|ci)|"
    r"(?:yarn|pnpm|bun)\s+add|npx|bunx|uvx)\b"
)
VALUE_FLAGS = frozenset("-i --index-url --extra-index-url -r --requirement -c --constraint "
                        "--registry --prefix --cache-dir --python -f --find-links -e --editable".split())
DISPLAY_FLAGS = frozenset("-q -v --quiet --verbose --no-cache-dir --upgrade -U -y --yes "
                          "--save --save-dev -D --user".split())
STOPWORDS = frozenset("please check it it's it’s and is safe thanks thank you por favor revisa y es seguro gracias".split())
EXTERNAL_URL = re.compile(r"(?:git\+(?:https?|ssh|git)|git|https?)://\S+", re.I)
INPUT_HEADER = re.compile(r"(?i)^(?:(?:review|check)\s+(?:(?:my|this)\s+)?)?"
                          r"(?:requirements\.txt|package\.json)\s*:\s*")


def command_args(text):
    try:
        words = shlex.split(text, comments=True)
    except ValueError:
        words = [word.strip("\"'") for word in text.split("#", 1)[0].split()]
    for word in words:
        if EXTERNAL_URL.fullmatch(word) or word in (".", "..", "..."):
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
    match = re.fullmatch(r"(?:should I install|I want to install|install|check|¿?es seguro instalar)\s+(.+?)\??"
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
    extras: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    blocked: bool = False
    lockfile: bool = False
    lookalikes: dict = field(default_factory=dict)
    non_ascii: set = field(default_factory=set)


def version_parts(token, eco):
    if eco == "pypi":
        return re.fullmatch(r"([\w.-]+(?:\[[\w,.-]+\])?)\s*((?:[<>=]|[!~]=).*)", token, re.ASCII)
    return re.fullmatch(r"((?:@[\w.-]+/)?[\w.-]+)@(.*)", token, re.ASCII)


def spec(out, token, eco):
    if eco == "npm" and re.fullmatch(r"(?:github:|file:)\S+|[\w.-]+/[\w.-]+(?:#\S+)?", token):
        out.items.append(Candidate(token, eco, external=True))
        out.external.add((eco, token))
        return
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
    name, version = token, None
    if eco == "pypi":
        parts = version_parts(token, eco)
        if parts:
            name, version = parts.groups()
    else:
        parts = re.fullmatch(r"((?:@[\w.-]+/)?[\w.-]+)(?:@(.*))?", token)
        if parts:
            name, version = parts.groups()
    if not name.isascii() and re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]+", name):
        key = (eco, normalize(name, eco))
        out.items.append(Candidate(name, eco, version))
        out.non_ascii.add(key)
        folded = key[1].translate(str.maketrans("аеорсхуі", "aeopcxyi"))
        if folded != key[1] and any(normalize(folded, registry) in known for registry, known in KNOWN.items()):
            out.lookalikes[key] = folded
        return
    pattern = PY_SPEC if eco == "pypi" else NPM_SPEC
    match = pattern.fullmatch(token)
    if match:
        out.items.append(Candidate(match[1], eco, match[2]))
        extras = re.search(r"\[[\w,.-]+\]", token, re.ASCII)
        if extras:
            out.extras[(eco, normalize(match[1], eco))] = extras[0]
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
    eco = "npm" if cmd.split()[0] in ("npm", "npx", "bunx", "yarn", "pnpm", "bun") else "pypi"
    if cmd == "npm ci":
        out.errors.append("Paste the contents of package.json to check npm ci")
        return
    skip = False
    for token in args:
        if skip:
            skip = False
        elif token.split("=", 1)[0] in VALUE_FLAGS:
            flag = token.split("=", 1)[0]
            skip = "=" not in token
            if flag in ("-r", "--requirement", "-c", "--constraint"):
                out.errors.append("Paste the file contents to check these requirements")
            elif flag in ("-i", "--index-url", "--extra-index-url", "--registry"):
                out.errors.append("Custom index not verified. Possible dependency confusion.")
            elif flag in ("-e", "--editable"):
                out.errors.append("Local path not evaluated")
            else:
                out.errors.append("External install option was not evaluated")
        elif token.startswith((".", "/", "~")):
            out.errors.append("Local path not evaluated")
        elif token.startswith("-"):
            if token not in DISPLAY_FLAGS:
                out.errors.append("Unsupported install option")
        else:
            spec(out, token, eco)
            if runner:
                break
    if len(out.errors) != errors:
        out.uncertain.update((eco, item.name) for item in out.items[start:])
    elif len(out.items) == start:
        out.errors.append("Paste package.json or package names" if eco == "npm" else "Paste the package names")


def json_manifest(text):
    out = Parsed()
    try:
        data = json.loads(text)
    except ValueError:
        out.kind = "manifest"
        out.errors.append("Incomplete JSON. Paste a valid package.json file.")
        for section in re.findall(r'"(?:devDependencies|dependencies)"\s*:\s*\{([^{}]*)', text):
            for name, version in re.findall(r'"([^"]+)"\s*:\s*"([^"]+)"', section):
                spec(out, name + "@" + version, "npm")
        return out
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
    if "lockfileVersion" in data:
        out.lockfile = True
        for path, entry in data.get("packages", {}).items():
            if "node_modules/" in path and isinstance(entry, dict):
                version = entry.get("version")
                if isinstance(version, str):
                    spec(out, path.rsplit("node_modules/", 1)[1] + "@" + version, "npm")
                else:
                    out.errors.append("Missing version in package-lock.json")
        if not out.items:
            for name, entry in data.get("dependencies", {}).items():
                if isinstance(entry, dict) and isinstance(entry.get("version"), str):
                    spec(out, name + "@" + entry["version"], "npm")
        if out.items:
            return out
    for key in ("dependencies", "devDependencies"):
        deps = data.get(key, {})
        if not isinstance(deps, dict):
            out.errors.append(f"Expected an object for {key}")
            continue
        for name, version in deps.items():
            if not isinstance(version, str):
                out.errors.append(f"Expected a version string for {name}")
                continue
            spec(out, version if EXTERNAL_URL.fullmatch(version) else name + "@" + version, "npm")
    return out


def poetry_lock(text):
    out = Parsed()
    out.kind = "manifest"
    out.lockfile = True
    for entry in text.split("[[package]]")[1:]:
        name = re.search(r'\bname\s*=\s*"([^"]+)"', entry)
        version = re.search(r'\bversion\s*=\s*"([^"]+)"', entry)
        if name and version:
            spec(out, name[1] + "==" + version[1], "pypi")
    return out


def toml_manifest(text):
    out = Parsed()
    out.kind = "manifest"
    text = re.sub(r"(\[(?:project|tool\.poetry(?:\.dependencies)?)\])[ \t]+", r"\1\n", text)
    text = re.sub(r'(?<=["\]]) +(?=[\w.-]+\s*=|\[tool\.)', "\n", text)
    try:
        import tomllib
    except ImportError:
        deps = re.search(r"dependencies\s*=\s*\[([^\]]*)\]", text)
        if deps:
            for dep in re.findall(r"""['"]([^'"]+)['"]""", deps[1]):
                spec(out, dep.replace(" ", ""), "pypi")
        if "[tool.poetry.dependencies]" in text:
            section = text.split("[tool.poetry.dependencies]", 1)[1].split("[", 1)[0]
            for name, v in re.findall(r"""([\w.-]+)\s*=\s*["']([^"']+)["']""", section):
                if name != "python":
                    out.items.append(Candidate(name, "pypi", None if v == "*" else v))
        if not out.items:
            out.errors.append("Paste dependencies as requirements.txt")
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


def parse(text):
    out = Parsed()
    if not isinstance(text, str) or not text.strip():
        return out
    text = re.sub(r"^@bouncer\s+", "", text.strip(), flags=re.I).strip()
    header = INPUT_HEADER.match(text)
    if header:
        text = text[header.end():]
    fenced = re.fullmatch(r"\x60\x60\x60[\w.-]*\s+(.*?)\s*\x60\x60\x60", text, re.S)
    if fenced:
        text = fenced[1].strip()
    if text.startswith("{"):
        return json_manifest(text)
    if text.startswith(("#", "[[package]]")) and "[[package]]" in text:
        return poetry_lock(text)
    if text.casefold() in {"help", "ayuda", "hi", "what is bouncer?"}:
        return Parsed(notes=["Try pip install requests, npm install express, or import numpy"])
    if text.casefold() in {"details", "safe", "why", "explain"}:
        return Parsed(notes=["Run a check first"])
    text = re.sub(r"^check (?:these |my )?imports:\s*", "", text, flags=re.I)
    if re.search(r"\b(?:curl|wget)\b[^|\n]*\|\s*(?:sudo\s+)?(?:sh|bash|zsh)\b", text):
        return Parsed("command", errors=["Blocked a remote script piped to a shell"], blocked=True)
    if re.match(r"^(?:conda|mamba)\s+install\b", text):
        return Parsed("command", errors=["Conda channel not checked. Paste pip install names for a PyPI check."])
    if text.startswith("-e "):
        text = "pip install " + text
    requested = re.search(r"\b(?:allow|block|review)\s+(?:for\s+)?(?:package\s+)?([\w.-]+)[?!]?$",
                          text, re.I)
    if requested and not COMMAND.search(text):
        text = requested[1]
    if len(text) > 1 and text[0] == text[-1] and text[0] in ("'", '"'):
        text = text[1:-1].strip()
    npm_token = NPM_SPEC.fullmatch(text)
    if npm_token and (npm_token[2] or npm_token[1].startswith("@")):
        spec(out, text, "npm")
        out.kind = "manifest"
        return out
    if not COMMAND.search(text):
        question = plain_question(text)
        if question:
            return question
    if re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/?", text):
        return Parsed("github_repo", errors=["Repository contents were not checked"])
    if text.startswith("[packages]") or re.search(r"\binstall_requires\s*=", text):
        return Parsed("manifest", errors=["Paste the package names or requirements.txt contents"])
    if re.search(r"(?m)^\[(project|tool\.poetry(?:\.dependencies)?)\]", text):
        return toml_manifest(text)
    kinds = set()
    if "\n" not in text and text.startswith("#") and re.search(r"\s(?:-r |--hash=)", text):
        # A collapsed comment has lost its boundary. Recover explicit constraints only.
        text = re.sub(r"^#.*?(?=\s[\w.-]+(?:==|>=|~=)|\s-r )", "", text).strip()
        out.errors.append("Comment boundaries are unclear. Paste the requirements file contents.")
    if text.startswith(("import ", "from ")) and not re.search(r"""(?:from\s+|import\s+)['"]""", text):
        text = re.sub(r"[,;]?\s+(?=from\s+[\w.]+\s+import\b)", "\n", text)
        lines = []
        for line in text.splitlines():
            head, sep, tail = line.partition(" import ") if line.startswith("from ") else ("", "", line)
            lines.append(head + sep + re.sub(r"[,;]?\s+(?=import\s+)", "\n", tail))
        text = "\n".join(lines)
    has_command = any(COMMAND.search(line) and not line.lstrip().startswith(("import ", "from ", "#"))
                      for line in text.splitlines())
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "//", "\x60\x60\x60")):
            continue
        match = COMMAND.search(line)
        if match and not line.startswith(("import ", "from ", "'", '"', "print(")):
            kinds.add("command")
            if re.search(r"\bsudo\s+$", line[:match.start()]):
                out.notes.append("Avoid sudo pip. Use a virtual environment.")
            body, _, tail = line[match.start():].partition(";")
            if tail and re.search(r"\b(?:curl|wget|rm|sh|bash|sudo|powershell|python|node|eval)\b", tail):
                out.errors.append("Additional shell command not verified")
            body = re.sub(r"\s+and\s+(?=" + COMMAND.pattern + ")", " && ", body)
            segments = re.split(r"&&|\|\||\|", body)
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
            if has_command and "command" not in kinds:
                continue
            if re.search(r"(?:^|\s)(?:-r|--requirement)\s+", line):
                kinds.add("manifest")
                out.errors.append("Paste the file contents of included requirements")
                line = re.sub(r"(?:^|\s)(?:-r|--requirement)\s+\S+", " ", line)
            line = re.sub(r"\s*--hash=\S+", "", line)
            line = re.sub(r"(?:^|(?<=\s))[\w.-]+\s*@\s*(?=(?:git\+)?(?:git|https?|ssh)://)",
                          "", line, flags=re.I)
            dep, marker, _ = line.split("#")[0].partition(";")
            dep = re.sub(r"\s*(==|!=|~=|<=|>=|<|>|,)\s*", r"\1", dep.strip())
            tokens = dep.split()
            if any(len(t) > 214 for t in tokens):
                out.errors.append("Paste a shorter package name or install command")
                continue
            valid = all(EXTERNAL_URL.fullmatch(t) or PY_SPEC.fullmatch(t) or version_parts(t, "pypi")
                        for t in tokens)
            evidence = header or len(tokens) == 1 or any(
                EXTERNAL_URL.fullmatch(t) or version_parts(t, "pypi") or normalize(t, "pypi") in KNOWN["pypi"]
                for t in tokens
            )
            if len(tokens) == 1 and not tokens[0].isascii() and not valid:
                spec(out, tokens[0], "pypi")
                kinds.add("manifest")
            elif "command" not in kinds and tokens and valid and evidence:
                kinds.add("manifest")
                if marker:
                    out.errors.append("Conditional requirement was not evaluated")
                    for token in tokens[:-1]:
                        spec(out, token, "pypi")
                else:
                    for token in tokens:
                        spec(out, token, "pypi")
    out.kind = kinds.pop() if len(kinds) == 1 else ("mixed" if kinds else "unknown")
    return out
