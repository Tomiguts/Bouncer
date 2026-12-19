import asyncio
import re
import time
from datetime import datetime, timezone
from uuid import uuid4

from uagents import Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    TextContent,
    chat_protocol_spec,
)

from bouncer_engine import check
from fetch_users_ping import track_shipmas_user
from render import (
    HELP,
    INTRO,
    detect_lang,
    render_details,
    render_no_packages,
    render_phantoms,
    render_safe,
    render_timeout,
    render_unparsed,
    render_verdict,
)

protocol = Protocol(spec=chat_protocol_spec)

ENGINE_BUDGET_S = 9.0   # the engine stops its own lookups at this point
HARD_LIMIT_S = 12.0     # the agent answers no later than this, whatever happens
DEMO = "Is this safe? pip install reqeusts langchain fake-ai-helper-999"

COMMANDS = {
    "help": "help", "ayuda": "help", "?": "help", "commands": "help", "comandos": "help",
    "hi": "intro", "hello": "intro", "hey": "intro", "start": "intro", "hola": "intro",
    "buenas": "intro", "buenos dias": "intro", "buenas tardes": "intro", "buenas noches": "intro",
    "who are you": "intro", "what can you do": "intro", "quien eres": "intro",
    "que haces": "intro", "que puedes hacer": "intro",
    "details": "details", "detail": "details", "evidence": "details",
    "detalles": "details", "detalle": "details", "evidencia": "details",
    "safe": "safe", "seguro": "safe",
    "phantoms": "phantoms", "phantom": "phantoms", "fantasmas": "phantoms",
}
# Words dropped before matching, so "show details please" or "ver detalles" still match.
FILLER = frozenset(
    "please pls plz show me the give command cmd "
    "por favor porfa dame muestrame mostrar ver el la los las comando".split()
)
MENTION = re.compile(r"@[\w.-]+|\bagent1q[0-9a-z]{20,}\b|^\s*bouncer\b[\s,:]*", re.I)
# Text that talks about installing packages; used when the engine found none.
INSTALL_HINT = re.compile(
    r"\b(pip3?|pipx|npm|npx|yarn|pnpm|uv|uvx|poetry|conda|install|instalar|instala|"
    r"requirements|package\.json|check|revisa|revisar|verifica|safe|seguro|segura|dependenc\w*|librer\w*|paquetes?|packages?|librar\w*)\b", re.I)
ACCENTS = str.maketrans("áéíóúüñ¿¡", "aeiouun  ")


def normalize(text: str) -> str:
    """Lowercase, drop @mentions / agent addresses / accents / punctuation / filler words."""
    text = MENTION.sub(" ", text or "").lower().translate(ACCENTS)
    text = re.sub(r"[^\w?]+", " ", text)
    words = [w for w in text.replace("?", " ? ").split() if w not in FILLER]
    if len(words) > 1:
        words = [w for w in words if w != "?"]
    return " ".join(words)


# ASI:One prefixes messages with "@bouncer " or "@agent1q... ". The engine cannot read a manifest or
# JSON with that in front, so drop it. Only our own handle/address: "@types/node" must stay.
LEADING_MENTION = re.compile(r"^\s*(?:@?(?:bouncer|agent1q[0-9a-z]{20,})\b[\s,:]*)+", re.I)
INSTALL_CMD = re.compile(r"\b(pip3?|pipx|npm|npx|yarn|pnpm|uv|uvx|poetry|conda)\b", re.I)


def prepare(text: str) -> str:
    """Put one-line import lists on separate lines, which is what the engine reads.

    ASI:One sends "Check these imports: import request, from botocore import client" as one
    line; the engine only understands imports that sit on their own lines.
    """
    text = LEADING_MENTION.sub("", text, count=1)
    if INSTALL_CMD.search(text) or not re.search(r"\bimport\s+\w", text) or "\n" in text.strip():
        return text
    body = re.sub(r"^.*?\bimports?\s*:\s*", "", text, count=1, flags=re.I)
    body = re.sub(r"\s*;\s*|\s*,\s*(?=(?:from|import)\b)", "\n", body)
    return body.strip()


def route(text: str) -> str:
    return COMMANDS.get(normalize(text), "check")


def _last_key(sender: str) -> str:
    return f"last:{sender}"


async def run_check(text: str) -> tuple[dict | None, float]:
    """Run the blocking engine in a worker thread with a hard time limit."""
    started = time.monotonic()
    try:
        verdict = await asyncio.wait_for(
            asyncio.to_thread(check, text, ENGINE_BUDGET_S), timeout=HARD_LIMIT_S
        )
    except Exception:
        verdict = None
    return verdict, time.monotonic() - started


async def reply(ctx: Context, sender: str, text: str) -> None:
    await ctx.send(
        sender,
        ChatMessage(
            timestamp=datetime.now(timezone.utc),
            msg_id=uuid4(),
            content=[TextContent(type="text", text=text)],
        ),
    )


@protocol.on_message(ChatMessage)
async def handle_message(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(
        sender,
        ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id),
    )
    text = (msg.text() or "").strip()
    if not text:
        return
    track_shipmas_user(sender)  # background, hashed sender, no message text sent
    command = route(text)
    lang = detect_lang(text)
    # Debug aid: the raw text of short messages (<= 300 chars) is logged to see what ASI:One sends.
    if command != "check" or len(text) <= 300:
        ctx.logger.info(f"msg route={command} lang={lang} len={len(text)} text={text[:300]!r}")
    try:
        if command == "help":
            answer = HELP[lang]
        elif command == "intro":
            answer = INTRO[lang]
        elif command in ("details", "safe", "phantoms"):
            last = ctx.storage.get(_last_key(sender)) or {}
            answer = {"details": render_details, "safe": render_safe,
                      "phantoms": render_phantoms}[command](last)
        else:
            verdict, elapsed = await run_check(prepare(text))
            if verdict is None:
                ctx.logger.warning(f"check timed out or failed after {elapsed:.2f}s")
                answer = render_timeout(HARD_LIMIT_S)
            else:
                ctx.logger.info(
                    f"check overall={verdict['overall']} packages={len(verdict['findings'])} "
                    f"engine_ms={verdict['total_latency_ms']} wall_s={elapsed:.2f}"
                )
                if verdict["findings"]:
                    answer = render_verdict(verdict)
                elif verdict["overall"] in ("REVIEW", "BLOCK"):
                    answer = render_unparsed(verdict, lang)
                elif INSTALL_HINT.search(MENTION.sub(" ", text)):
                    answer = render_no_packages(lang)
                else:
                    answer = INTRO[lang]
                if verdict["findings"]:
                    try:
                        ctx.storage.set(_last_key(sender), verdict)
                    except Exception:
                        ctx.logger.exception("storage.set failed")
    except Exception:
        ctx.logger.exception("handler failed")
        answer = "⚠️ Something went wrong while checking. Please try again."
    await reply(ctx, sender, answer)


@protocol.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


async def self_test(ctx: Context) -> None:
    """Log whether requests + threads work here and how long the demo takes."""
    verdict, elapsed = await run_check(DEMO)
    if verdict is None:
        ctx.logger.error(f"selftest FAILED: no verdict within {HARD_LIMIT_S}s")
        return
    summary = ", ".join(f"{f['name']}={f['verdict']}" for f in verdict["findings"])
    ctx.logger.info(
        f"selftest overall={verdict['overall']} [{summary}] engine_ms={verdict['total_latency_ms']} "
        f"wall_s={elapsed:.2f} errors={verdict['errors'][:3]}"
    )
