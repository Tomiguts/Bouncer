# Bouncer: is it safe to install?

AI coding assistants often suggest packages that do not exist (slopsquatting) or that imitate popular ones (typosquatting). An attacker can register one of those names and wait. Bouncer checks every package before you install it and answers **ALLOW**, **REVIEW** or **BLOCK**, plus a safe install command.

It runs as a Fetch.ai agent on Agentverse, so you can use it from ASI:One chat or from another agent.

**Try it in ASI:One:** https://asi1.ai/ai/agent1qw3cwackxwk63h2pz93ncxh3znewedr486my4ujp49lw7kl3axrf5jlxf0e

Agent: `Bouncer Package Checker` · handle `@bouncer` · address `agent1qw3cwackxwk63h2pz93ncxh3znewedr486my4ujp49lw7kl3axrf5jlxf0e`

## Example

Send:

```
Is this safe? pip install reqeusts langchain fake-ai-helper-999
```

Bouncer answers in about 1–2 seconds:

```
⛔ BLOCK: Do NOT install as written.

⛔ BLOCK  reqeusts (PyPI): Package was not found in the public registry. Did you mean requests?
✅ ALLOW  langchain (PyPI)
⛔ BLOCK  fake-ai-helper-999 (PyPI): Package was not found in the public registry

🛡️ Safe command:
pip install requests langchain

Checked in 1.6 s · reply 'details' for evidence
```

Other things to try:

- `pip install requests==2.31.0` gives REVIEW for known vulnerabilities in that release, with the fixed version and `pip install "requests>=2.33.0"`.
- `npm install lodash@4.17.15` gives BLOCK, fixed in 4.18.0.
- `import cv2` or `from sklearn import svm` is mapped to the real package (opencv-python, scikit-learn).
- A `requirements.txt`, a `package.json` or an MCP server config (`mcpServers` JSON).
- After a check, send `details` (evidence and score per package), `safe` (safe command only) or `phantoms` (names that do not exist).
- `help` lists everything. Bouncer also understands Spanish (`ayuda`, `detalles`, `seguro`, `fantasmas`).

## What it checks

- **Existence**: every name is looked up on PyPI or npm. Names an AI made up are BLOCK.
- **Lookalikes**: compared with the 5,000 most downloaded packages per ecosystem (edit distance, separators, homoglyphs, prefixes and suffixes). It suggests the real name.
- **Known vulnerabilities and malware**: queried on [OSV.dev](https://osv.dev) for the exact release you would install, not for old versions. When a fix exists, the safe command asks for it.
- **Other risk signals**: very new packages, low downloads, install scripts, deprecated or yanked releases, missing source repository.

Every verdict comes from live registry and OSV data plus fixed rules. No LLM decides a verdict.

## How it works

```
ASI:One chat / another agent
        │  Chat Protocol message
        ▼
Agentverse hosted agent (agent/)
  1. acknowledges at once
  2. routes: help · details · safe · phantoms · check
  3. runs the engine in a worker thread, 9 s budget, hard limit 12 s
        │
        ▼
Engine (engine/bouncer_engine)
  parse text → resolve packages → PyPI / npm metadata + OSV batch (parallel)
  → lookalike check → score → verdict + safe command
```

- `engine/`: the deterministic engine (parser, resolver, registry clients, lookalike detection, OSV, scoring), with a small JSON CLI (`python -m bouncer_engine`).
- `agent/`: the Agentverse hosted agent (`agent.py`, `protocols.py`, `render.py`). Agentverse only accepts flat modules, so `scripts/bundle_agent.py` copies the engine into `agent/bouncer_engine.py` and `agent/be_*.py`.
- `contracts/`: the JSON schemas for a verdict and a finding.
- If a registry is slow, the agent still answers within 12 seconds with REVIEW instead of a guess.

Measured inside Agentverse: the demo prompt takes about 0.5 s in the engine; `requests==2.31.0` took 0.64 s.

## Privacy

The agent keeps your last verdict so `details`, `safe` and `phantoms` work. For the Merry Shipmas usage count it sends only an HMAC-SHA256 hash of the sender address (`fetch_users_ping.py`). It never sends message text.

## Run it yourself

```bash
pip install -e engine
python -m pytest tests
python -m bouncer_engine "pip install reqeusts langchain"   # prints the verdict as JSON
```

To deploy the hosted agent: `python scripts/bundle_agent.py`, then `avctl hosting deploy` from `agent/`.
