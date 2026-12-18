# STATUS log
Each agent appends at the end of every session:
`## YYYY-MM-DD HH:MM · Agent A|B` → Done / Next / Blockers / Contract change requests

## 2026-12-17 | Agent B | Engine B1-B4

**Done / Hecho**
- Shipped the parser, resolver, PyPI/npm clients, 5,000 download-ranked names per ecosystem, lookalike detection, scoring, safe command, phantom names, CLI and labeled evaluation on b/engine. Registry and lookalike code was written by Agent B.
- 42 offline pytest tests passed on Python 3.12.10. Installed the distribution in an isolated environment and validated the live CLI JSON with the frozen Draft 2020-12 schemas.
- Live demo: reqeusts BLOCK (requests lookalike and PyPI 404), langchain ALLOW, fake-ai-helper-999 BLOCK (404). Generated pip install requests langchain. Installed CLI took 1,001 ms wall time, including 609 ms in the engine.
- Live evaluation: 42/42 correct, zero false BLOCKs among 26 popular-package cases, p50 516 ms, p95 766 ms. Replaced an incomplete npm popularity dataset after its first evaluation produced three false BLOCKs.
- Scoring assumption: fewer than 100 weekly npm downloads adds 15 points. Version constraints with unverified release metadata get REVIEW.

**Next / Siguiente**
- Friday: OSV batch checks with exact versions, malicious advisories, vulnerability severity and verified fixes. Extend import mappings to 150+, harden manifest/MCP handling and evaluate older releases. Agent A owns hosted integration.

**Blockers / Bloqueos**
- None for the local B1-B4 gate. Python 3.10 and the Hosted Agent were not exercised in this session.
