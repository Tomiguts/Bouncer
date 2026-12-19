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

## 2026-12-18 | Agent B | OSV fixed versions

**Done / Hecho**
- Findings now carry the first later OSV fix boundary present in registry metadata that clears all advisories of the selected version. Complex ranges are checked with a version-specific OSV batch. The public contract is unchanged.
- The safe command includes the corrected requirement for vulnerability-only findings. Live checks produced pip install "requests>=2.33.0" for requests==2.19.0 and npm install minimist@1.2.6 for minimist@1.2.5.
- 76 offline pytest tests passed. The existing bundler produced 12 modules in a temporary directory; the live requests check ran against that bundle in 8.688 s.

**Next / Siguiente**
- Agent A can rebundle from this engine commit for the hosted agent.

**Blockers / Bloqueos**
- None for the handoff. Incomplete OSV data or a timeout can leave the fix unset; this occurred during live retries.

## Agent B | Invalid version constraints
- Done: Invalid version syntax retains the package name and supplied constraint in a REVIEW finding with UNVERIFIED. The quoted ASI:One ellipsis regression passes. All 82 tests passed offline.
- Next: Agent A can rebundle the engine.
- Blockers: None.

## Agent B | Audit items 2 to 5
- Done: UNVERIFIED scores once (25 maximum), with individual failures retained in errors. BLOCK requires a blocking signal. Commands stop at prose boundaries and malformed shell quotes fall back to whitespace splitting. Added plain package questions. All 97 offline tests passed, including the audit examples. Local bundle parser smoke test passed.
- Next: Agent A to rebundle and verify the suggestion in ASI:One.
- Blockers: None for the engine.

## Agent B | Ecosystem inference and known package questions
- Done: Unqualified package lists use unambiguous peers as context. Remaining ambiguous names are checked in both registries; a 404 in the other registry does not block an existing package. Known names accept case-insensitive safe/ok/use questions. Removed the parser/typosquat/resolve import cycle. All 105 offline tests passed; the 12-module local bundle passed static cycle inspection including nested imports and both requested parser examples.
- Next: Agent A to rebundle and check on Agentverse.
- Blockers: None for local handoff.

## Agent B | PyPI wheel detection
- Done: The source-only signal checks every artifact published for the selected release. Recorded NumPy and pandas metadata reproduce the hosted Linux/Python 3.10 environment and verify ALLOW with clean OSV responses. Linux/Python 3.12 selects the reported latest versions in the fixtures. The docopt source-only regression still returns REVIEW. All 107 offline tests passed.
- Next: Agent A to rebundle and check the exact message in ASI:One.
- Blockers: None for local handoff.

## Agent B | Profile input examples
- Done: Requirements text accepts file headings and whitespace-separated specs. package.json dependency maps preserve npm constraints. Regression tests cover top-level Python imports and stdlib exclusion. External Git URLs get their own REVIEW finding and are omitted from the safe command.
- Verification: 115 offline tests passed. Four representative profile inputs returned findings locally with live registry and OSV calls: requirements BLOCK, package.json BLOCK, Python imports BLOCK, external URL REVIEW with Flask ALLOW.
- Next: Rebundle and verify the four prompts on the hosted agent.
- Blockers: None for the engine.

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

## Agent B | ASI:One follow-up regressions
- Done: Verdict words before npm commands do not affect the package findings. Unicode lookalikes remain visible and show the non-ASCII validation reason. A verified replacement stays in the safe command even when the blocked name has its own advisory. Low downloads alone do not discard the replacement. Missing verification, advisories and other risk signals prevent an installation suggestion.
- Verified: All 243 offline tests passed, including both input formats for the new regressions. The local bundle returned BLOCK for both names in the exact ASI:One message against live registries and OSV. It returned npm install cross-env for the standalone and mixed examples.
- Next: Rebundle and deploy from the new b/engine commit to verify hosted presentation.
- Blockers: None for the engine.
