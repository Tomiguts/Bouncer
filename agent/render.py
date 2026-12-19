"""Plain-text rendering of an engine Verdict (contracts/verdict.schema.json)."""

import re

ICON = {"ALLOW": "✅", "REVIEW": "⚠️", "BLOCK": "⛔", "EMPTY": "ℹ️"}
HEADLINE = {
    "ALLOW": "Looks safe to install.",
    "REVIEW": "Review before installing.",
    "BLOCK": "Do NOT install as written.",
}
ECO = {"pypi": "PyPI", "npm": "npm"}

HELP = {
    "en": (
        "🛡️ Bouncer checks packages before you install them.\n\n"
        "Paste any of these:\n\n"
        "- an install command: pip install reqeusts langchain\n"
        "- code imports: import cv2, from sklearn import svm\n"
        "- requirements.txt or package.json\n"
        "- an MCP server config (mcpServers JSON)\n\n"
        "Each package gets ALLOW / REVIEW / BLOCK, plus a safe install command.\n\n"
        "After a check, send: details · safe · phantoms"
    ),
    "es": (
        "🛡️ Bouncer revisa paquetes antes de que los instales.\n\n"
        "Pega cualquiera de estos:\n\n"
        "- un comando de instalación: pip install reqeusts langchain\n"
        "- imports de código: import cv2, from sklearn import svm\n"
        "- requirements.txt o package.json\n"
        "- una configuración de servidor MCP (JSON mcpServers)\n\n"
        "Cada paquete recibe ALLOW / REVIEW / BLOCK y un comando seguro.\n\n"
        "Después de una revisión, escribe: detalles · seguro · fantasmas"
    ),
}

INTRO = {
    "en": (
        "👋 I'm Bouncer. I check packages before you install them: phantom names an AI made up, "
        "lookalikes of popular packages, and known vulnerabilities in the exact version.\n\n"
        "Try: Is this safe? pip install reqeusts langchain\n\n"
        "Send 'help' for everything I can read."
    ),
    "es": (
        "👋 Soy Bouncer. Reviso paquetes antes de que los instales: nombres fantasma que inventó una IA, "
        "imitaciones de paquetes populares y vulnerabilidades conocidas de la versión exacta.\n\n"
        "Prueba: ¿Es seguro? pip install reqeusts langchain\n\n"
        "Escribe 'ayuda' para ver todo lo que puedo leer."
    ),
}

SPANISH = frozenset(
    "hola buenas buenos dias días tardes noches gracias ayuda ayúdame que qué como cómo es esto "
    "seguro segura instalar instalo puedo paquete paquetes revisa revisar dime por favor porfa "
    "quien quién eres hace haces sirves para una uno los las del con mi".split()
)


def detect_lang(text: str) -> str:
    """Tiny heuristic: Spanish if it has Spanish punctuation/accents or common words."""
    lowered = (text or "").lower()
    if any(ch in lowered for ch in "¿¡ñáéíóú"):
        return "es"
    words = set("".join(ch if ch.isalnum() else " " for ch in lowered).split())
    return "es" if len(words & SPANISH) >= 1 else "en"


def _version(f: dict) -> str:
    v = f.get("version") or ""
    # pypi constraints start with an operator ("==2.19.0"); npm ones are bare ("4.18.2")
    return ("@" + v if f.get("ecosystem") == "npm" else v if v[:1] in "=<>!~" else " " + v) if v else ""


# Exception class names (ValueError, ConnectTimeout, ...) are for logs, never for users.
_EXC = re.compile(r"\s*\(?\b\w*(?:Error|Exception|Timeout)\b\)?")


def _clean(text: str) -> str:
    return re.sub(r"\s{2,}", " ", _EXC.sub("", text or "")).strip(" :;,")


def _code(command: str) -> str:
    """Code block, so chat clients keep the command on its own and copyable."""
    return f"```\n{command}\n```"


def _top_reason(f: dict) -> str:
    reasons = sorted(f.get("reasons") or [], key=lambda r: -(r.get("points") or 0))
    return _clean(reasons[0]["detail"]) if reasons else ""


def render_verdict(v: dict, cached: bool = False) -> str:
    """Short verdict: one line per package, safe command, latency footer."""
    overall = v.get("overall", "EMPTY")
    if not v.get("findings"):
        return INTRO["en"] if overall == "EMPTY" else render_unparsed(v)
    # ASI:One joins single newlines into one paragraph: one list item per package,
    # separated by blank lines, and the safe command in a code block.
    lines = [f"{ICON[overall]} **{overall}**: {HEADLINE[overall]}", ""]
    for f in v["findings"]:
        line = f"- {ICON[f['verdict']]} **{f['verdict']}** {f['name']}{_version(f)} ({ECO.get(f['ecosystem'], f['ecosystem'])})"
        reason = _top_reason(f)
        # An ALLOW can still carry a low-score advisory; never hide why a fix is offered.
        if reason and (f["verdict"] != "ALLOW" or any((r.get("points") or 0) > 0 for r in f.get("reasons") or [])):
            line += f": {reason}"
        if f.get("suggestion") and "did you mean" not in line.lower():
            line += f". Did you mean {f['suggestion']}?"
        if f.get("fixed_version"):
            line += f". Fixed in {f['fixed_version']}"
        lines += [line, ""]
    if v.get("safe_command"):
        lines += ["🛡️ Safe command:", "", _code(v["safe_command"]), ""]
    if v.get("truncated"):
        lines += [f"✂️ Checked the first {len(v['findings'])} packages only. Send the rest in another message.", ""]
    took = "Same result as a check in the last 10 min" if cached else f"Checked in {v.get('total_latency_ms', 0) / 1000:.1f} s"
    lines += [f"{took} · reply 'details' for evidence"]
    return "\n".join(lines)


def render_details(v: dict) -> str:
    """All reasons with points and sources."""
    if not v or not v.get("findings"):
        return "No previous check to explain. Paste an install command first."
    lines = ["🔎 Evidence for the last check:"]
    for f in v["findings"]:
        lines.append("")
        lines.append(f"{ICON[f['verdict']]} **{f['name']}{_version(f)}** ({ECO.get(f['ecosystem'], f['ecosystem'])})"
                     f": {f['verdict']}, risk score {f['score']}/100")
        lines.append("")
        if f.get("source_hint"):
            lines.append(f"- Imported as '{f['source_hint']}'")
        for r in f.get("reasons") or []:
            pts = f" (+{r['points']})" if r.get("points") else ""
            lines.append(f"- {_clean(r['detail'])}{pts} [{r.get('source', '')}]")
        if f.get("suggestion"):
            lines.append(f"- Real package: {f['suggestion']}")
        if f.get("fixed_version"):
            lines.append(f"- Fixed in version {f['fixed_version']}")
    notes = list(dict.fromkeys(n for n in (_clean(e) for e in v.get("errors") or []) if n))
    if notes:
        lines += ["", "Notes:", ""] + [f"- {n}" for n in notes[:8]]
    return "\n".join(lines)


def render_safe(v: dict) -> str:
    if not v or not v.get("findings"):
        return "No previous check. Paste an install command first."
    if v.get("safe_command"):
        return "🛡️ Safe command:\n\n" + _code(v["safe_command"])
    return "No package in the last check was safe enough to include in a command."


def render_phantoms(v: dict) -> str:
    if not v or not v.get("findings"):
        return "No previous check. Paste an install command first."
    names = v.get("phantoms") or []
    if not names:
        return "No phantom packages in the last check: every name exists in its registry."
    return ("👻 These names do not exist in the registry. AI assistants often invent them, "
            "and attackers register them later:\n\n" + "\n".join(f"- {n}" for n in names))


def render_no_packages(lang: str = "en") -> str:
    """The text talks about installing but no package could be found in it."""
    if lang == "es":
        return ("🤔 No encontré paquetes en eso. Pega el comando de instalación tal cual, "
                "p. ej. pip install requests flask o npm install express.")
    return ("🤔 I could not find packages in that. Paste the install command itself, "
            "e.g. pip install requests flask or npm install express.")


def render_unparsed(v: dict, lang: str = "en") -> str:
    """REVIEW/BLOCK with no findings: an install command whose packages could not be read."""
    notes = list(dict.fromkeys(n for n in (_clean(e) for e in v.get("errors") or []) if n))
    why = "; ".join(notes[:3]) or "unreadable package specification"
    if lang == "es":
        return (f"⚠️ REVIEW: veo un comando de instalación, pero no pude leer sus paquetes ({why}). "
                "No lo instales todavía. Revisa el nombre y la versión y envíalo de nuevo, "
                'p. ej. pip install "requests>=2.33.0".')
    return (f"⚠️ REVIEW: I see an install command but could not read its packages ({why}). "
            "Do not install it yet. Check the name and version and send it again, "
            'e.g. pip install "requests>=2.33.0".')


def render_timeout(seconds: float) -> str:
    return (f"⚠️ REVIEW: I could not finish verifying these packages within {seconds:.0f} s "
            "(registries were slow). Do not install them yet; try again in a moment.")
