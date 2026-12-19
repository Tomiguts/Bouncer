# STATUS log
Each agent appends at the end of every session:
`## YYYY-MM-DD HH:MM · Agent A|B` → Done / Next / Blockers / Contract change requests

## 2026-12-17 19:10 · Agent A
**Done**
- Installed avctl v0.2.0, logged in, pulled hosted agent `agent1qw3cwackxwk63h2pz93ncxh3znewedr486my4ujp49lw7kl3axrf5jlxf0e` into `agent/` (status: running, revision 1). Nothing pushed, deployed or committed.
- A1 (from `agent/.avctl/rules/hosted_agent_reference.md` and `avctl` help, https://github.com/fetchai/avctl):
  - Multi-file: yes, flat `.py` modules (`agent.py`, `protocols.py`, `http_client.py`). Sub-packages (needed for `engine/bouncer_engine/`): NOT verified.
  - Secrets: `avctl hosting secret set`, read with `os.environ`. None set today.
  - Storage: `ctx.storage.get/set`; CLI `avctl hosting storage`.
  - Deploy from here: `avctl hosting deploy`, logs with `avctl hosting logs` (deploy not run yet).
- Ran the pulled code's `build_verdicts` locally (uagents stubbed, real registry calls) with the demo prompt: 11.4 s; reqeusts=BLOCK (only "not found", no typosquat), fake-ai-helper-999=BLOCK, langchain=BLOCK (false: OSV queried without a version).

**Next**
- A2/A3 on top of the pulled files, then deploy (overwrites the live code) and test the ASI:One link.

**Blockers**
- Owner to confirm the approach before code changes and deploy.

## 2026-12-17 19:30 · Agent A — A1 sources (addendum)
- Agent: "Bouncer Package Checker", handle @bouncer, `agent1qw3cwackxwk63h2pz93ncxh3znewedr486my4ujp49lw7kl3axrf5jlxf0e`.
- Multi-file: documented, flat modules only (`from message import Sentence`). Sub-folders/packages NOT documented. https://docs.agentverse.ai/documentation/create-agents/hosted-code-editor
  -> Plan: `scripts/bundle_agent.py` flattens `engine/bouncer_engine/*` into top-level modules (or one file) unless a test deploy proves packages work.
- Secrets: "Agent Settings" panel in Build tab; read via `os.environ` (only shown in examples, not specified). CLI: `avctl hosting secret set|list|delete`.
- ctx.storage: API NOT documented; only "global variables reset after each invocation, use Agent Storage". https://docs.agentverse.ai/v-2/documentation/create-agents/hosted-agents.md . Known from uagents: `ctx.storage.get/set/has/remove`, JSON-serializable values. Limits unknown.
- Allowed packages: https://docs.agentverse.ai/v-2/documentation/advanced-usages/allowed-imports.md and `avctl hosting package list` (includes requests 2.32.3, uagents 0.26.1, openai). No timeout/CPU limits documented.
- CLI deploy: https://github.com/fetchai/avctl (`avctl hosting deploy|logs|status`).
- Owner's reported bug "python-dateutil==4.0.0 does not exist": checked PyPI, 4.0.0 exists and is latest. Not a bug. Bug "requests BLOCK for old vulns" confirmed in same code path (OSV queried without version; langchain also falsely BLOCK).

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

## Agent B | Version-specific OSV and handoff to Claude Code

**Done / Hecho**
- Engine commit f861b1b queries OSV in a versioned batch for selected registry releases, including verified typo replacements. Ambiguous selections and incomplete checks produce UNVERIFIED. Public engine and registry contracts were preserved.
- 60 offline pytest tests passed. Added recorded metadata and advisory regressions for popular packages, old versions, typo targets, missing names, npm lifecycle scripts, Python source builds, requirements, Git URLs and OSV failures.
- Live: requests 2.34.2 ALLOW; requests==2.31.0 REVIEW with three distinct moderate advisories. The demo returned both expected BLOCKs, langchain ALLOW and pip install requests langchain in 1.828 s.
- Live eval: 36/42 matched, zero false BLOCKs. Six cases returned REVIEW on upstream connection or availability errors. p50 1,531 ms / p95 4,719 ms.
- Claude Code (Agent A) acknowledged the merge handoff for b/engine f861b1b and the need to include osv.py and versions.py in the bundle.

**Next / Siguiente**
- Agent A to integrate the branch and validate the hosted bundle. Platform-specific or unsupported constraints can require manual verification. PyPI source builds expose no reliable lifecycle-hook signal in registry metadata.

**Blockers / Bloqueos**
- No local merge handoff blocker. Registry and OSV availability affected the live evaluation.

## 2026-12-17 22:45 · Agent A — A2/A3/A4 live on Agentverse
**Done**
- Backup of the original hosted code in `agent_backup_v1/` (restorable with `avctl hosting deploy` from that folder; verified once: same code digest `13f20539…` as revision 1).
- `scripts/bundle_agent.py`: flattens the engine from git ref `b/engine` (committed code only; `--ref WORKTREE` for disk) into top-level `agent/bouncer_engine.py` + `agent/be_*.py`; JSON data embedded in `agent/be_data.py`. Asserts every rewrite and rejects `__file__`.
- `agent/protocols.py` + `agent/render.py`: immediate ChatAcknowledgement, routing (`help`, `details`, `safe`, `phantoms`, default check), last verdict per sender in `ctx.storage`, engine budget 9 s + hard `asyncio.wait_for` 12 s -> REVIEW fallback text. Startup self-test logs the demo verdict and timing.
- Verified locally: flattened engine == packaged engine on all 42 `tests/eval_cases.json` inputs (second run; first run had 4 REVIEW-vs-ALLOW diffs on popular packages from cold-network timeouts in the package run). Handlers tested with a fake ctx (uagents stubbed), incl. the 12 s timeout path.
- Deploy 1 (rev 2) FAILED: `NameError: __file__` (hosted runtime does not define it). Restored backup (rev 3), fixed bundler, redeployed. Live now: rev 5, engine `b/engine` @ 67925a1.
- Measured inside Agentverse (startup self-test log): demo prompt -> reqeusts=BLOCK, langchain=ALLOW, fake-ai-helper-999=BLOCK, engine 478-501 ms. So `requests` and `ThreadPoolExecutor` work in the hosted runtime.
- ASI:One link: https://asi1.ai/ai/bouncer (handle `bouncer` in Agentverse search; `avctl agent view` shows handle null). Not yet tested in ASI:One by the owner.
- Owner bug (1) fixed by B's versioned OSV: `pip install requests` ALLOW; `requests==2.19.0` BLOCK with 5 GHSA advisories.

**Next**
- Owner tests the ASI:One link; check `avctl hosting logs` for real message latency (`check ... wall_s=`).
- Commit agent/ + bundler on `a/agent` (use a separate worktree: Codex shares this checkout on `b/engine`).
- A5 telemetry (fetch_users_ping), cards, Agentverse description (currently cut off: "...per package plus").

**Blockers / notes for Agent B**
- Cold first lookups can turn popular packages into REVIEW (UNVERIFIED) when a registry call misses the 3 s cap.
- `pip install requests==2.19.0 requests` gave "OSV advisory details unavailable" once (6.2 s).
- Shared checkout: both agents work in the same folder. Agent A switched branches briefly and switched back to `b/engine`; no files changed.

## 2026-12-17 23:05 · Agent A — redeploy from f861b1b
- Rebundled with `--ref f861b1be1d22a49a76c0731799c05b9ed3624732`: output byte-identical to the live rev 5 (67925a1 only changed docs). Redeployed: rev 6, running, self-test in Agentverse 555 ms with expected verdicts. No user messages in logs yet.

## 2026-12-18 00:30 · Agent A — owner ASI:One test + fixes
**Owner test in ASI:One** (https://asi1.ai/ai/agent1qw3cwackxwk63h2pz93ncxh3znewedr486my4ujp49lw7kl3axrf5jlxf0e): 6/6 verdicts correct; engine 0.3-1.4 s; end-to-end 5-8 s (the rest is ASI:One routing, not the agent).
Issues found: `help` answered "no packages found"; vulnerability REVIEW gives no safe command; greetings got a terse reply.

**Done (agent/ only, tested locally with fake ctx + real registries)**
- Router normalizes before matching: strips @mentions, `agent1q…` addresses, leading "bouncer,", accents, punctuation, case, filler words ("show … please", "ver …", "comando …"). Spanish commands: ayuda, detalles, seguro, fantasmas.
- Greetings and messages with no packages -> short Bouncer intro + example, in Spanish or English (heuristic `detect_lang`).
- Short messages (<= 80 chars) are logged with route/lang to debug routing from real ASI:One traffic. The exact text ASI:One sent for "help" was not in the logs (old build did not log it); the new build will show it.
- `render.py` shows `fixed_version` ("Fixed in X") when the engine fills it.

**Contract-safe request for Agent B (engine, Finding.fixed_version already exists)**
- Fill `fixed_version` from OSV `affected[].ranges[].events[].fixed` for the matching package: the lowest version that fixes ALL advisories of the selected release, and that exists in the registry release list.
- In `safe_command`, when a finding's only risk reasons are VULN_* and `fixed_version` is set, include it as `pip install "requests>=X"` / `npm install "pkg@>=X"` instead of dropping it. Keep MALICIOUS and other REVIEW reasons excluded.
- Agent A rebundles from your commit once it lands; nothing to change on the agent side.
- Deployed rev 7 (agent fixes above; engine unchanged at b/engine 67925a1). Startup self-test in Agentverse OK (561 ms). Owner's earlier ASI:One session in logs: engine 0.28-1.43 s per check; "help" and greeting both reached the engine as EMPTY.

## 2026-12-18 | Agent B | OSV fixed versions

**Done / Hecho**
- Findings now carry the first later OSV fix boundary present in registry metadata that clears all advisories of the selected version. Complex ranges are checked with a version-specific OSV batch. The public contract is unchanged.
- The safe command includes the corrected requirement for vulnerability-only findings. Live checks produced pip install "requests>=2.33.0" for requests==2.19.0 and npm install minimist@1.2.6 for minimist@1.2.5.
- 76 offline pytest tests passed. The existing bundler produced 12 modules in a temporary directory; the live requests check ran against that bundle in 8.688 s.

**Next / Siguiente**
- Agent A can rebundle from this engine commit for the hosted agent.

**Blockers / Bloqueos**
- None for the handoff. Incomplete OSV data or a timeout can leave the fix unset; this occurred during live retries.

## 2026-12-18 00:45 · Agent A — fixed_version live (engine 5720ff7)
**Done**
- `a/agent` fast-forwarded to b/engine 5720ff7 (ref only; shared checkout stays on b/engine). Bundle regenerated with `--ref 5720ff74995ba6a76f1eab3987a9cec25bfb0672`; no `__file__`.
- Local tests (real handlers, fake ctx, live registries): `requests==2.31.0` REVIEW "Fixed in 2.33.0", safe `pip install "requests>=2.33.0"`, details list 3 advisories; `lodash@4.17.15` BLOCK, fixed 4.18.0, safe `npm install lodash@4.18.0`; `requests` ALLOW; `langchain` ALLOW; demo unchanged (reqeusts BLOCK + suggestion, langchain ALLOW, fake-ai-helper-999 BLOCK, safe `pip install requests langchain`); help / Hola OK.
- Local latency was 4.5-9 s, but the previous engine (f861b1b) was equally slow on the same network at the same time -> local network, not the new code.
- Deployed rev 8. Agentverse self-test: demo 508 ms, expected verdicts.
- Root cause of the "help" bug confirmed from live logs (rev 7): ASI:One sends `@agent1qw3c…f0e help`. Rev 7+ strips it: `help`, `ayuda`, `Hola` routed correctly in production.

**Next**
- Owner re-tests `pip install requests==2.31.0` in ASI:One.
- Commit agent/ + bundler on `a/agent` (separate worktree). A5 telemetry.

**Blockers**
- None. `requests==2.31.0` used the full 9 s engine budget locally; watch its latency in Agentverse logs.

## 2026-12-18 01:10 · Agent A — commit, push, owner test on rev 8
**Done**
- Commit 6fad1e7 on `a/agent` (worktree `../bouncer-a`, b/engine untouched): agent/ (= deployed rev 8, engine 5720ff7) + scripts/bundle_agent.py. No .env, no keys (scanned staged diff and full branch history). Pushed to GitHub `Tomiguts/Bouncer` branch `a/agent` (also publishes B's engine commits up to 5720ff7).
- Owner test in ASI:One: `requests==2.31.0` REVIEW, Fixed in 2.33.0, correct safe command; `requests>=deleteall` REVIEW. Agentverse log: `requests==2.31.0` engine 636 ms (wall 0.64 s); `requests>=deleteall` 35 ms.
- ASI:One now also sends `@bouncer <text>` (handle mention), besides `@agent1q… <text>`. Both are stripped.

**Bug: `pip install "requests>=…"` answers with the greeting** (log: `text='@bouncer pip install "requests>=…"'`, `overall=REVIEW packages=0`). ASI:One sends a one-character ellipsis "…".
- Agent B (engine): when a spec has an invalid version part, still extract the package name (here `requests`) and return a REVIEW finding with UNVERIFIED for the version, instead of dropping it with only a parse error. Contract unchanged.
- Agent A (agent): when `overall` is REVIEW/BLOCK but `findings` is empty, render REVIEW with the engine errors instead of the intro. Tomorrow.

## Agent B | Invalid version constraints
- Done: Invalid version syntax retains the package name and supplied constraint in a REVIEW finding with UNVERIFIED. The quoted ASI:One ellipsis regression passes. All 82 tests passed offline.
- Next: Agent A can rebundle the engine.
- Blockers: None.

## 2026-12-18 16:25 · Agent A — A5 telemetry, REVIEW without findings, public README (rev 9)
**Done**
- A5: `agent/fetch_users_ping.py` copied unchanged from the official starter (github.com/nerdconf/shipmas-starter, fetch-agent/). `track_shipmas_user(sender)` runs after the ack for every non-empty message, in a background thread: it posts only `project_id`, `channel: fetch` and `hashed_person_id` (HMAC-SHA256, `u_<24 hex>`), never the message text. Verified locally against a fake endpoint (payload + `X-MS-Ingest-Key` header). In Agentverse it does nothing until the owner sets `MS_PROJECT_ID` and `MS_INGEST_KEY` with `avctl hosting secret set` (not set yet).
- Agent fix: overall REVIEW/BLOCK with no findings now renders "⚠️ REVIEW: I see an install command but could not read its packages (<engine error>)" (en/es) instead of the intro. Live check with `avctl chat`: `@bouncer pip install "requests>=…"` -> that REVIEW; `requests==2.31.0` -> REVIEW, Fixed in 2.33.0, engine 684 ms.
- Deployed rev 9 (engine still 5720ff7). Self-test 446 ms.
- Agentverse description shortened to 148 chars (the field cuts at about 160): "Checks pip and npm packages before you install: AI-invented names, typosquats and known vulnerabilities. ALLOW, REVIEW or BLOCK plus a safe command."
- Public `README.md` at the repo root (what it does, ASI:One link, example, how it works). GitHub repo Tomiguts/Bouncer is public; `main` only has the first commit, `a/agent` is ahead with no conflicts.

**Notes**
- `avctl chat` replies took 42-51 s end to end, all of it before the ack is sent (sending to the avctl platform identity). The agent handler itself took < 1 s. Owner's ASI:One session earlier: ack 1.9 s after receipt. Re-test in ASI:One.

**For Agent B (engine)**
- Still open: extract the package name when the version part is invalid (`requests>=…`).
- New: `pip install "requests>=…" por favor revisa` treats `por`, `favor`, `revisa` as PyPI packages (BLOCK as lookalikes of pbr / redis). Words after the command in natural-language text should not become packages, or at least not BLOCK.

## Agent B | Audit items 2 to 5
- Done: UNVERIFIED scores once (25 maximum), with individual failures retained in errors. BLOCK requires a blocking signal. Commands stop at prose boundaries and malformed shell quotes fall back to whitespace splitting. Added plain package questions. All 97 offline tests passed, including the audit examples. Local bundle parser smoke test passed.
- Next: Agent A to rebundle and verify the suggestion in ASI:One.
- Blockers: None for the engine.

## 2026-12-18 19:45 · Agent A — audit: ASI:One logs, engine 5606c80 live (rev 12), item 6
**Audit item 1 (hackblacksite, no reply in ASI:One)**
- Agentverse log: one message at 18:27:48 COT from an ASI:One sender, `check overall=ALLOW packages=2 engine_ms=622`, ack + reply envelopes sent at 18:27:51. Matches `npm install left-pad express` (the text itself was not logged: with the `@agent1q…` prefix it is > 80 chars). The agent replied in about 3 s; the reply was lost after Agentverse (ASI:One side). `avctl hosting logs` only returns the last ~30 lines, so nothing earlier can be checked.

**Done**
- Item 6 (agent): engine finds no packages but the text mentions install / pip / npm / conda / check / safe / requirements … -> "🤔 I could not find packages in that. Paste the install command itself, e.g. …" (en/es). Other text keeps the intro.
- Rebundled engine 5606c80. First deploy (rev 10) FAILED to start: "Circular imports detected". Agentverse rejects the cycle parsers -> typosquat -> resolve -> parsers even though the import is inside `plain_question`. Restored rev 9 code within a minute (rev 11), then fixed it in `scripts/bundle_agent.py`: the flat parser builds the normalized top names from `be_data` instead of importing `be_typosquat` (parser output identical to the packaged engine on the plain-question cases). The bundler now fails on any import cycle (verified: it reports the old cycle).
- Deployed rev 12. Self-test 534 ms. Live (`avctl chat`): left-pad express ALLOW/ALLOW (the audit's ASI:One suggestion); reqeusts requests BLOCK/ALLOW; `flask please check it` -> flask only; `"requests>=2.0" por favor revisa` -> requests only; `should I install lodash?` -> lodash npm ALLOW; `check flask, django and reqeusts` -> reqeusts BLOCK; `conda install numpy` -> item 6 text; `requests>=…` -> REVIEW requests. `avctl chat` latency is now normal (engine 0.5 s).
- Commit bb2d977 on `a/agent` + merge of b/engine 5606c80.

**For Agent B (engine) — P0 found live**
- `Can you check pip install numpy pandas …` is ALLOW locally (Windows) but REVIEW in Agentverse: "Source distribution requires a build; install hooks are unverified". `be_versions.usable_artifacts` matches wheels against `sysconfig.get_platform()`; on Linux that is `linux_x86_64`, which never matches `manylinux_*` / `musllinux_*` wheels. Reproduced locally by patching the platform to `linux-x86_64`: numpy, pandas, cryptography, pydantic-core all REVIEW. Every package with native wheels gets REVIEW in production. The user's platform is unknown to the hosted agent anyway, so accepting a wheel for any mainstream platform (manylinux / musllinux / macosx / win) is probably the right rule.
- Minor: `check express and left-pad` picks PyPI for `left-pad` (it is in both top lists). `is Django safe?` returns no packages (the agent now asks for the command).

## Agent B | Ecosystem inference and known package questions
- Done: Unqualified package lists use unambiguous peers as context. Remaining ambiguous names are checked in both registries; a 404 in the other registry does not block an existing package. Known names accept case-insensitive safe/ok/use questions. Removed the parser/typosquat/resolve import cycle. All 105 offline tests passed; the 12-module local bundle passed static cycle inspection including nested imports and both requested parser examples.
- Next: Agent A to rebundle and check on Agentverse.
- Blockers: None for local handoff.

## 2026-12-18 20:05 · Agent A — audit item 11 (reply format), engine cb307cc live (rev 14)
**Done**
- Item 11 (`agent/render.py`): ASI:One joins single newlines into one paragraph. Verdicts now use one `- ` list item per package separated by blank lines, bold verdicts, and the safe command in a code block (also for `safe`). `details`, `phantoms`, `help` and the intro use list items / blank lines too. Engine errors shown to users are stripped of exception class names (`ValueError`, `ConnectTimeout`, …), in the no-packages REVIEW text and in `details` notes.
- Rev 13: engine 5606c80 + item 6 + new format (deployed, self-test 512 ms).
- Engine cb307cc removed the import cycle itself; the bundler's parser rewrite is now optional and `check_cycles` still guards every bundle. **Rev 14 (live now): engine cb307cc + item 6 + item 11.** Self-test 518 ms.
- Live audit cases on rev 14 (`avctl chat`): left-pad express ALLOW/ALLOW (both npm); reqeusts requests BLOCK/ALLOW; `flask please check it` -> flask; `"requests>=2.0" por favor revisa` -> requests; `should I install lodash?` -> lodash npm; `check flask, django and reqeusts` -> reqeusts BLOCK; `conda install numpy` -> "could not find packages" text; `requests>=…` -> REVIEW; `is Django safe?` -> django ALLOW. Locally also `check express and left-pad` -> both npm.
- Commits 673cf35 (format) and the cb307cc bundle on `a/agent`, merged b/engine, merged to `main`.

**Still open for Agent B (P0)**
- Native wheels on Linux: live, `pip install numpy pandas` is still REVIEW "Source distribution requires a build" with cb307cc (see the 19:45 entry; `usable_artifacts` compares wheel tags with `sysconfig.get_platform()` = `linux_x86_64`, never `manylinux_*`). Reproduced locally on cb307cc by patching the platform.

## Agent B | PyPI wheel detection
- Done: The source-only signal checks every artifact published for the selected release. Recorded NumPy and pandas metadata reproduce the hosted Linux/Python 3.10 environment and verify ALLOW with clean OSV responses. Linux/Python 3.12 selects the reported latest versions in the fixtures. The docopt source-only regression still returns REVIEW. All 107 offline tests passed.
- Next: Agent A to rebundle and check the exact message in ASI:One.
- Blockers: None for local handoff.

## 2026-12-18 20:30 · Agent A — engine 690d60f live (rev 15): numpy/pandas ALLOW
**Done**
- Rebundled engine 690d60f (wheel detection across all release artifacts). No cycle (guard passes). Deployed **rev 15**, self-test 526 ms.
- Linux check (local, platform patched to linux-x86_64): numpy, pandas, cryptography, pydantic-core ALLOW; docopt (sdist only) REVIEW.
- Live (`avctl chat`): `pip install numpy pandas` ALLOW/ALLOW (engine 889 ms) and the apostrophe sentence ALLOW/ALLOW (711 ms); `pip install docopt` REVIEW "Source distribution requires a build" (240 ms). Other audit cases re-run live and unchanged: left-pad express ALLOW/ALLOW; reqeusts requests BLOCK/ALLOW; requests==2.31.0 REVIEW fixed in 2.33.0; demo prompt BLOCK/ALLOW/BLOCK; `should I install lodash?` ALLOW; `conda install numpy` asks for the command; `requests>=…` REVIEW.
- Still to verify by the owner in ASI:One: how the new reply format (list items + code block) renders there.

## Agent B | Profile input examples
- Done: Requirements text accepts file headings and whitespace-separated specs. package.json dependency maps preserve npm constraints. Regression tests cover top-level Python imports and stdlib exclusion. External Git URLs get their own REVIEW finding and are omitted from the safe command.
- Verification: 115 offline tests passed. Four representative profile inputs returned findings locally with live registry and OSV calls: requirements BLOCK, package.json BLOCK, Python imports BLOCK, external URL REVIEW with Flask ALLOW.
- Next: Rebundle and verify the four prompts on the hosted agent.
- Blockers: None for the engine.

## 2026-12-18 21:20 · Agent A — engine 4e55ca5 live (rev 16), starter prompts re-tested
**Done**
- Rebundled engine 4e55ca5 (profile manifests, imports, external sources). No cycle. Deployed **rev 16**, self-test 520 ms.
- Agent fix 1: ASI:One sends the profile prompt `Check these imports: import request, from botorcore import client` as ONE line, which the engine reads as `kind=unknown` (or as packages `request` and `from`). `protocols.prepare()` strips the "imports:" prefix and splits on `;` and `, from|import` into lines before the engine sees it. Skipped when the text has pip/npm/... or already has newlines.
- Agent fix 2: an ALLOW with a low-score advisory used to show a bare "ALLOW … Fixed in 3.1.3". It now shows the advisory (e.g. `flask==2.3.2: GHSA-68rp-wp8r-4726 affects flask 2.3.2. Fixed in 3.1.3`). Side effect: `left-pad` ALLOW now shows "Registry marks the project as deprecated or inactive".
- Live (`avctl chat`), the 4 profile prompts: (1) requests python-dateutil ALLOW/ALLOW; (2) left-pad express ALLOW/ALLOW; (3) requirements.txt text: flask==2.3.2 ALLOW (with advisory), requests ALLOW, reqeusts BLOCK, safe `pip install "flask>=3.1.3" requests`; (4) imports: request BLOCK (did you mean requests), botorcore BLOCK (did you mean botocore), safe `pip install requests botocore`.
- Live extras: package.json `{"dependencies":{react,left-pad,colourama}}`: react ALLOW, left-pad ALLOW, colourama BLOCK, safe `npm install react@18.3.1 left-pad@1.3.0`; `import request, from botocore import client`: request BLOCK, botocore ALLOW. Engine 509-743 ms.

**For Agent B (engine)**
- `Check these imports: import request, from botorcore import client` (one line, as on the profile) is not parsed by the engine; the agent now works around it. If you want it in the engine, parse `import X, from Y import Z` on one line.
- Scoring: `flask==2.3.2` has a published advisory (fixed in 3.1.3) but one moderate advisory scores 15 and stays ALLOW; the safe command still upgrades it. Decide if one moderate advisory should be REVIEW.

## 2026-12-18 21:30 · Agent A — strip the leading @handle before parsing (rev 17)
- Owner: in real ASI:One (rev 16) the package.json and the requirements.txt cases failed but passed in `avctl chat`. Log: `text='@bouncer Review my requirements.txt: flask==2.3.2 requests reqeusts'` -> `overall=EMPTY` (one line: ASI:One turns newlines into spaces). The package.json text was > 80 chars so not logged; reproduced as `@bouncer {"dependencies": …}`. In both, the engine returns `kind=unknown` only because of the `@bouncer ` prefix; without it, both parse (manifest).
- Fix (`agent/protocols.py`): `prepare()` drops a leading `@bouncer` / `@agent1q…` / `bouncer,` before the engine sees the text (only our own handle, so `@types/node` stays). Raw text of messages up to 300 chars is now logged (was 80).
- Deployed **rev 17**, self-test 422 ms. Live: `@bouncer {"dependencies": {"react": "^18.2.0", "left-pad": "1.3.0", "colourama": "1.0.0"}}` -> react ALLOW, left-pad ALLOW, colourama BLOCK (engine 741 ms). Locally with the exact texts: requirements one-liner -> flask ALLOW (advisory, fixed 3.1.3), requests ALLOW, reqeusts BLOCK; `@bouncer npm install @types/node` -> ALLOW.

## 2026-12-18 22:05 · Agent A — matrix rows 38/49/50/57/58 (agent), site v4, rev 18
**Done**
- Site: REMOVED badge for npm `-security` placeholders in "Try it here" (owner's hand edit) + `docs/CASES_MATRIX.md`, PR #8 merged; Pages republished and verified in a browser (`crossenv` -> REMOVED, `express` -> EXISTS).
- Row 58 (per-sender session): already keyed `last:{sender}`; verified with two senders: `details`/`why` each return their own check, a third sender gets "No previous check".
- Row 49: `why`, `explain`, `por qué`, `explica` are aliases of `details`.
- Row 50: input over 20 KB (engine limit) is cut at a line break and the reply ends with "✂️ Your message was very long, so I only read the first 20 KB". Emoji-only / random text -> intro.
- Row 57: identical checks (after the `@bouncer` strip) within 10 min are served from `ctx.storage` (`cache:<sha256>`, max 50, oldest evicted). Only complete verdicts with findings and no errors are cached. Footer says "Same result as a check in the last 10 min".
- Row 38: the truncation note now states the real count ("Checked the first N packages only"). **The cap itself is 25 in the engine (`be_resolve`, `bouncer_engine`) and in the frozen contract text ("more than 25 packages"); raising it to 50 is Agent B's / a contract decision.**
- Deployed **rev 18** (engine still 4e55ca5), self-test 453 ms. Live with `@bouncer ` prefix and newlines collapsed (starred rows 1, 2, 12, 21, 22, 25, 32, 34, 39, 44, 45): all answered as expected; engine 0.3-1.9 s; repeat of row 1 served from cache in 0.05 s.

**For Agent B (from the matrix policy)**
- Row 5 / 32: `flask==2.3.2` (one moderate advisory) is ALLOW; policy says any advisory on the pinned version -> at least REVIEW.
- Row 38: cap 25 -> 50 if you and the owner agree (contract text says 25).

## 2026-12-18 | Agent B | Case matrix

**Done / Hecho**
- Engine and tests in 87e71020a16a925069cceda008df518e0ba738eb. Verified all 60 matrix IDs against pytest XML, both written and ASI-formatted inputs. All 235 offline tests passed. The local flattened bundle also passed the 120 matrix variants and static cycle inspection.
- Live local registry and OSV checks returned REVIEW for flask==2.3.2 (>=3.1.3), requests==2.31.0 (>=2.33.0) and lodash@4.17.21 (4.18.0). The demo returned BLOCK/ALLOW/BLOCK with the expected safe command.
- Withdrawn npm versions can disappear from registry metadata. Exact compromised pins retain GitHub evidence from https://github.com/advisories/GHSA-mh6f-8j2x-4483 and https://github.com/advisories/GHSA-pjwm-rvh2-c87w. Both row 29 pins returned BLOCK in a live local check.

**Product decisions**
- Keep English engine messages. Unknown markers, missing includes, malformed manifests, custom indexes and unsupported local installs require review or a request for content. Remote scripts piped into a shell are blocked. Low downloads and lifecycle scripts each require at least REVIEW. Preserve individual signal weights for evidence.
- Regular stateless check() retains the 25-package command cap. Larger requests in CheckSession and recognized lockfiles use batches of 25 with a total cap of 50, an explicit truncation note and no partial safe command. Lockfiles have a 2 MiB input limit, other inputs 20 KiB.
- One caller-owned CheckSession per sender provides last-result follow-ups and a ten-minute cache of the most recent verdict, including errors. A retry stays within the registry time budget. Rows 49, 53, 55, 57 and 58 exercise this interface. No global session state.

**Next / Siguiente**
- Agent A to rebundle, connect sender-specific caching or equivalent storage and re-test starred cases in ASI:One. The two offline formats verify input handling; hosted routing and response formatting need separate checks.

**Blockers / Bloqueos**
- No engine blocker. Hosted deployment and chat verification belong to Agent A.

## 2026-12-18 22:15 · Agent A — engine 87e7102 live (rev 21), starred rows re-tested
**Done**
- Rebundled engine 87e7102 (60/60 matrix rows). No cycle. The agent calls `CheckSession().check()` (fresh per check) to get the 50-package limit. Its in-memory session is not used: Agentverse resets memory between messages, so the per-sender `details` session and the 10-minute cache stay in `ctx.storage` (rev 18 code).
- Found live on rev 19: the storage cache survives redeploys, so rev 19 served rev 18 verdicts (flask==2.3.2 ALLOW). Fix: `bundle_agent.py` writes `BUNDLE_REF` (engine commit) into `be_data.py`; cache keys include it, so each new engine bundle starts with an empty cache (rev 20).
- Emoji/punctuation-only messages route to the intro without calling the engine (the engine returns REVIEW "Unsupported package specification" for them).
- The engine now puts "Did you mean X?" in the reason; render no longer appends it twice (rev 21).
- **Rev 21 live**, self-test 462 ms. Live on rev 20/21 with `@bouncer ` prefix and collapsed newlines, starred rows: 1 requests flask ALLOW/ALLOW; 2 reqeusts BLOCK + requests; 12 git URL REVIEW, flask ALLOW; 21 left-pad express ALLOW/ALLOW; 22 expresss BLOCK, exprses BLOCK "npm security holding package. Did you mean express?"; 25 @angular/core @types/node ALLOW; 32 flask==2.3.2 REVIEW fixed 3.1.3, reqeusts BLOCK, safe `pip install "flask>=3.1.3" requests numpy==2.2.6`; 34 package.json with devDependencies: colourama BLOCK; 39 imports one line: request BLOCK, botocore ALLOW; 44 demo BLOCK/ALLOW/BLOCK; 45 lodash / Django / flask-django-reqeusts as expected. Also event-stream@3.3.6 BLOCK (compromised release), emoji -> intro, repeat -> cache (0.05 s). Engine 0.3-1.4 s.

## Agent B | ASI:One follow-up regressions
- Done: Verdict words before npm commands do not affect the package findings. Unicode lookalikes remain visible and show the non-ASCII validation reason. A verified replacement stays in the safe command even when the blocked name has its own advisory. Low downloads alone do not discard the replacement. Missing verification, advisories and other risk signals prevent an installation suggestion.
- Verified: All 243 offline tests passed, including both input formats for the new regressions. The local bundle returned BLOCK for both names in the exact ASI:One message against live registries and OSV. It returned npm install cross-env for the standalone and mixed examples.
- Next: Rebundle and deploy from the new b/engine commit to verify hosted presentation.
- Blockers: None for the engine.

## 2026-12-18 22:40 · Agent A — engine 425c486 live (rev 22), site v5, Spanish follow-ups
**Done**
- Site: owner's patch (`exprses` -> REMOVED, `expresss` -> SUSPICIOUS for npm 0.0.0 placeholders) copied into `site/`, PR #11 merged, Pages republished, verified in a browser. `site_v4_patch/` was never tracked; deleted from the shared checkout.
- Follow-ups: `fold()` removes accents (NFKD) and `normalize()` maps `por que` -> `porque` BEFORE dropping the filler word `por`, which used to turn "por qué" into "que" (-> engine -> greeting). Now `por qué`, `por qué?`, `¿Por qué?`, `POR QUÉ`, `porque`, `pq`, `xq`, `explica`, `explícame`, `detalles`, `why?`, `WHY?` all route to `details`. Phrases like `why should I install lodash?` and `por favor revisa flask` still go to the check.
- Rebundled engine 425c486 (cycle guard passes; cache keyed on `425c486`). Deployed **rev 22**, self-test 475 ms.
- Live (`avctl chat`, `@bouncer ` prefix): all starred rows as on rev 21 (1, 2, 12, 21, 22, 25, 32, 34, 39, 44, 45), plus `crossenv` BLOCK with `npm install cross-env`, `рython-dateutil` (Cyrillic р) BLOCK "Did you mean python-dateutil? (homoglyph)", and the six follow-ups (`por qué`, `por qué?`, `porque`, `explica`, `detalles`, `why?`) each returned the evidence of the last check (logs: `route=details`). Engine 0.3-1.6 s.
