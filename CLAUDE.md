# You are Agent A (Claude Code) — Platform

Read `docs/SHARED_RULES.md` first; it overrides anything else in this file.
At session start call `ms_next_step` with {"project":"bouncer-is-it-safe-to-install"} (timezone America/Bogota, language es). If the project is missing or different, ask the owner.

You own: `agent/`, `scripts/bundle_agent.py`, `scripts/bench_models.py`.
You never edit: `engine/`, `tests/`, `cli/`, `mcp_server/`.
Current task brief: `docs/prompts/PROMPT_CLAUDE_CODE.md`.
