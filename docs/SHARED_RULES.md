# Shared rules (both agents)

Project: **Bouncer — Is it safe to install?** · Merry Shipmas slug `bouncer-is-it-safe-to-install`
Main challenge Fetch.ai (ASI:One agent, real job < 20 s). Power-ups: Nebius (open model via Token Factory, model + latency visible), Shelled (one module built with Shelled, with evidence).
Full plan: `docs/Bouncer_Plan_EN.pdf`. Contracts: `contracts/` (FROZEN).

Deadlines (Bogotá, UTC-5): feature freeze **Fri Dec 18 22:00**, submission **Sat Dec 19 12:00**.

1. Folder ownership. Agent A (Claude Code) owns `agent/`, `scripts/bundle_agent.py`, `scripts/bench_models.py`.
   Agent B (Codex) owns `engine/`, `tests/`, `cli/`, `mcp_server/`, `scripts/eval.py`, `scripts/build_top_lists.py`.
   Never edit the other agent's folders. Shared docs: append only.
2. `contracts/` is frozen. Need a change? Write a request in `docs/STATUS.md` and stop on that point; the owner decides.
3. Engine is pure: stdlib + `requests`, no httpx, no async, no global mutable state, Python 3.10+, never raises.
4. All network calls: timeout <= 3 s, run in parallel with `concurrent.futures.ThreadPoolExecutor`, max 25 packages per check.
5. No secrets in code or git. Read from env (`.env` locally, Agentverse secrets in prod). `.env` is gitignored.
6. Code, comments, commit messages and README in English. Talk to the owner in Spanish.
7. Small commits with clear messages. If git is initialized, work on branch `a/<topic>` (A) or `b/<topic>` (B).
8. End every session by appending to `docs/STATUS.md`: Done / Next / Blockers.
9. Do not mark things as working unless you ran them. Say exactly what you verified and what you could not.

## Update 2026-12-17
- Nebius is out. No `NEBIUS_*` env vars, no Nebius code. LLM is optional (`LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`), off by default.
- `docs/TASKS.md` is the source of truth for order and deadlines.
