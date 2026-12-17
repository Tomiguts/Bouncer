# TASKS — compressed plan (replaces the day table in the PDF)
Written Thu Dec 17 16:40 COT. Nothing was built before this. Times are Bogota (COT, UTC-5).

HARD DATES: feature freeze **Fri Dec 18 22:00** · submit **Sat Dec 19 12:00** · official close Sun Dec 20 02:59.

## Decisions that changed (they override the prompts and the PDF)
1. **No Nebius.** The owner dropped that power-up (it needs a card). Do NOT add Nebius code or `NEBIUS_*` env vars.
2. **LLM is optional and OFF by default.** The verdict text is written by a deterministic template in `agent/llm.py`.
   If `LLM_API_KEY` is set, `agent/llm.py` may call any OpenAI-compatible endpoint (`LLM_BASE_URL`, `LLM_MODEL`) to rephrase the text, with a 4 s timeout and a fallback to the template. Never needed for the demo.
   (So `Verdict.model` / `llm_latency_ms` stay null unless the LLM is used.)
3. **Power-ups:** Fetch.ai (main) + Shelled (optional). Shelled credits are not claimed yet (the official code is exhausted).
   Decision gate Fri 10:00: if the owner has Shelled credits, the registries/typosquat module is built there; otherwise Agent B writes it and we drop the Shelled power-up. Do not wait for Shelled.
4. **Cut list (do not build):** GitHub Action, README badge, payments, pretty CLI. Optional only if ahead: local MCP server, Phantom Registry.
5. **Publish v1 ASAP.** Reviews take time to arrive; they need a live version first. Goal: v1 live by Fri 10:00.

## Tonight (Thu 17, 19:00 -> ~01:00)
### Owner (15 min, before the agents start)
- [ ] Open the folder in VS Code, run `git init`, commit the current files.
- [ ] In Agentverse: create a Hosted Agent named "bouncer" (blank). Give Agent A the address when it asks.
- [ ] Start both agents with the KICKOFF prompts (docs/prompts/KICKOFF_*.md).

### Agent A (Claude Code) — platform
- [ ] A1 (45 min max): research the 4 Agentverse questions in PROMPT_CLAUDE_CODE.md (multi-file, secrets, ctx.storage, CLI/MCP deploy). Write findings + links in STATUS.md.
- [ ] A2: `agent/agent.py` chat protocol + immediate ack + command routing, using `agent/fake_engine.py` (fixed valid Verdict).
- [ ] A3: `agent/render.py` -> plain-text formatted verdict (works even if cards fail). This is the v1 output.
- [ ] A4: deploy to the Hosted Agent (bundle to one file if multi-file is unsupported), open the ASI:One link, test the demo prompt.
- [ ] A5: ask the Merry Shipmas MCP (`ms_next_step`) for the exact telemetry format (`fetch_users_ping.py`, MS_PROJECT_ID / MS_INGEST_KEY) and for how to verify the agent address.
GATE Thu ~01:00: the ASI:One link answers `Is this safe? pip install reqeusts langchain fake-ai-helper-999` with a text verdict.

### Agent B (Codex) — engine
- [ ] B1: `engine/bouncer_engine/__init__.py` with `check()`, `parsers.py`, `resolve.py` (+ tests, offline).
- [ ] B2: `registries/pypi.py`, `registries/npm.py` (existence, first release, install scripts) + `typosquat.py` with the top lists.
- [ ] B3: `scoring.py` (rules in PDF section 7), `safe_command`, `phantoms`.
- [ ] B4: CLI `python -m bouncer_engine "pip install ..."`; `scripts/eval.py` with 30+ labeled cases.
GATE Thu ~01:00: demo prompt returns reqeusts=BLOCK (typosquat), fake-ai-helper-999=BLOCK (not found), langchain=ALLOW, in < 4 s.

## Friday 18
### 08:00-12:00
- Owner: merge A+B to main; swap in the real engine (A changes one import); in Merry Shipmas: verify the agent address, add the live link, **Publish v1**. Give 2 reviews in the café/feedback (>2 real minutes each) and ask for 2 back.
- Decision gate 10:00: Shelled credits or not (see above).
- A: OSV is B's; A does `ctx.storage` cache + last-result per sender, telemetry in a background thread (timeout 1.5 s, never blocks), 12 s time guard.
- B: OSV querybatch + vulns/MAL- advisories, import map (150+), MCP-config + package.json + manifest parsing, eval >= 95 %, 0 false BLOCK on popular packages.
### 12:00-17:00
- A: interactive card (try `custom`; if it does not render from the Hosted Agent, keep text) + buttons from storage. Agentverse README. Agent-to-agent `CheckRequest/CheckVerdict`.
- B: GitHub repo reader (raw.githubusercontent.com), alternatives suggestion (verified to exist), hardening, latency numbers (p50/p95 over 20 prompts).
- Owner: first real users (Discord, friends), collect feedback.
### 17:00-21:00
- Both: implement the one change asked for in reviews/feedback. Log it in `docs/FEEDBACK_LOG.md` ("they said X, we changed Y"). Publish v2 in Merry Shipmas.
- Owner: create the public GitHub repo and push (nothing secret; `.env` is ignored).
### 22:00 FEATURE FREEZE — only fixes after this.

## Saturday 19
- 08:00-11:00 QA end to end (checklist in the PDF section 10): link opens in a private window, address verified, demo prompt < 10 s, telemetry counting, no keys in the repo, Agentverse agent Active.
- 11:00-12:00 SUBMIT the Merry Shipmas forms (Fetch.ai; Shelled only if we really used it).
- 12:00-14:59 buffer. Fixes only.
- Dec 20-25: check the agent is Active every morning.

## Definition of done for each agent session
Append to `docs/STATUS.md`: Done / Next / Blockers. Do not claim anything works that you did not run.
