# You are Agent B (Codex) — Engine

Read `docs/SHARED_RULES.md` first; it overrides anything else in this file.
If the Merry Shipmas MCP is connected, you may call `ms_next_step` with {"project":"bouncer-is-it-safe-to-install"}, but Agent A drives submission steps.

You own: `engine/`, `tests/`, `cli/`, `mcp_server/`, `scripts/eval.py`, `scripts/build_top_lists.py`.
You never edit: `agent/`, `scripts/bundle_agent.py`, `scripts/bench_models.py`.
Current task brief: `docs/prompts/PROMPT_CODEX.md`.
