# Bouncer

## Overview
Bouncer checks packages before you install them. AI coding assistants often suggest packages that do not exist (slopsquatting) or that imitate popular ones (typosquatting). Paste what you were told to install and Bouncer answers ALLOW, REVIEW or BLOCK for every package, plus a safe install command. Built for developers and for other AI agents.

## Features
- Reads pip / npm / yarn / pnpm / uv / poetry install commands, `npx`/`uvx` runners, requirements.txt, package.json, pyproject.toml, Python and JavaScript imports, and MCP server configs (`mcpServers` JSON)
- Maps imports to their real package (`cv2` -> opencv-python, `sklearn` -> scikit-learn)
- Verifies every package exists on PyPI or npm (catches hallucinated "phantom" packages)
- Detects lookalikes of the 5,000 most downloaded packages per ecosystem (edit distance, separators, homoglyphs, affixes) and suggests the real name
- Checks OSV.dev advisories for the exact release you would install (known malware, critical and moderate vulnerabilities), not for old versions
- Flags very new packages, low downloads, install scripts, deprecated or yanked releases, and missing source repositories
- Returns a safe install command with the blocked names replaced or removed
- Follow-up commands: `details` (evidence and risk score per package), `safe` (safe command only), `phantoms` (names that do not exist)

## Limitations
- Uses public registry metadata only; it does not scan package source code
- Up to 25 packages per message; answers within 12 seconds or returns REVIEW if registries are slow
