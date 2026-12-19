import asyncio
import hashlib
import re
import time
import unicodedata
from datetime import datetime, timezone
from uuid import uuid4

from uagents import Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    TextContent,
    chat_protocol_spec,
)

from be_data import BUNDLE_REF
from bouncer_engine import CheckSession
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
    "why": "details", "explain": "details", "porque": "details", "pq": "details", "xq": "details",
    "explica": "details", "explicame": "details", "explicar": "details",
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
def fold(text: str) -> str:
    """Remove accents (é -> e, ñ -> n, ü -> u) so Spanish commands match with or without them."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def normalize(text: str) -> str:
    """Lowercase, drop @mentions / agent addresses / accents / punctuation / filler words."""
    text = fold(MENTION.sub(" ", text or "").lower())
    text = re.sub(r"\bpor\s+que\b", "porque", text)   # "por qué" / "por que" / "porque"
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
    if not re.search(r"[A-Za-z0-9]", LEADING_MENTION.sub("", text)):
        return "intro"  # only emoji or punctuation: nothing to check
    return COMMANDS.get(normalize(text), "check")


def _last_key(sender: str) -> str:
    # Per-sender session: "details" / "safe" / "phantoms" only ever read the sender's own verdict.
    return f"last:{sender}"


MAX_INPUT_BYTES = 20000      # the engine refuses more than 20 KiB
CACHE_TTL_S = 600            # identical checks within 10 minutes are served from storage
CACHE_MAX = 50               # cached verdicts kept; the oldest is evicted first


def cap_input(text: str) -> tuple[str, bool]:
    """Keep the first ~20 KB, cut at a line break when possible."""
    data = text.encode("utf-8")
    if len(data) <= MAX_INPUT_BYTES:
        return text, False
    head = data[:MAX_INPUT_BYTES].decode("utf-8", "ignore")
    cut = head.rfind("\n")
    return (head[:cut] if cut > MAX_INPUT_BYTES // 2 else head), True


def _cache_key(text: str) -> str:
    # Keyed on the engine commit too: storage survives redeploys, old verdicts must not.
    return f"cache:{BUNDLE_REF}:" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def cache_get(ctx: Context, text: str) -> dict | None:
    try:
        hit = ctx.storage.get(_cache_key(text))
        if hit and time.time() - hit["at"] < CACHE_TTL_S:
            return hit["verdict"]
    except Exception:
        ctx.logger.exception("cache read failed")
    return None


def cache_put(ctx: Context, text: str, verdict: dict) -> None:
    """Only complete answers are cached: a timeout or registry error is retried next time."""
    if verdict.get("errors") or not verdict.get("findings"):
        return
    try:
        key = _cache_key(text)
        index = [k for k in (ctx.storage.get("cache_index") or []) if k != key] + [key]
        for old in index[:-CACHE_MAX]:
            try:
                ctx.storage.remove(old)
            except Exception:
                pass
        ctx.storage.set("cache_index", index[-CACHE_MAX:])
        ctx.storage.set(key, {"at": time.time(), "verdict": verdict})
    except Exception:
        ctx.logger.exception("cache write failed")


def _engine_check(text: str) -> dict:
    # A fresh CheckSession per check gives the engine's 50-package limit (batches of 25).
    # Its in-memory session is not used: Agentverse resets memory between messages,
    # so the per-sender session and the 10-minute cache live in ctx.storage instead.
    return CheckSession().check(text, ENGINE_BUDGET_S)


async def run_check(text: str) -> tuple[dict | None, float]:
    """Run the blocking engine in a worker thread with a hard time limit."""
    started = time.monotonic()
    try:
        verdict = await asyncio.wait_for(
            asyncio.to_thread(_engine_check, text), timeout=HARD_LIMIT_S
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
            query, capped = cap_input(prepare(text))
            started = time.monotonic()
            verdict = cache_get(ctx, query)
            cached = verdict is not None
            if cached:
                elapsed = time.monotonic() - started
            else:
                verdict, elapsed = await run_check(query)
                if verdict is not None:
                    cache_put(ctx, query, verdict)
            if verdict is None:
                ctx.logger.warning(f"check timed out or failed after {elapsed:.2f}s")
                answer = render_timeout(HARD_LIMIT_S)
            else:
                ctx.logger.info(
                    f"check overall={verdict['overall']} packages={len(verdict['findings'])} "
                    f"engine_ms={verdict['total_latency_ms']} wall_s={elapsed:.2f}"
                    f"{' cached' if cached else ''}{' capped' if capped else ''}"
                )
                if verdict["findings"]:
                    answer = render_verdict(verdict, cached=cached)
                elif verdict["overall"] in ("REVIEW", "BLOCK"):
                    answer = render_unparsed(verdict, lang)
                elif INSTALL_HINT.search(MENTION.sub(" ", text)):
                    answer = render_no_packages(lang)
                else:
                    answer = INTRO[lang]
                if capped:
                    answer += ("\n\n✂️ Your message was very long, so I only read the first "
                               f"{MAX_INPUT_BYTES // 1000} KB. Send the rest in another message.")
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
