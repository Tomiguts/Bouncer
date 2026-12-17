# Bouncer contracts (FROZEN after Day 1)

The ONLY shared surface between Agent A (agent/) and Agent B (engine/).
Changing anything here requires a note in docs/STATUS.md and owner approval.

## Public engine API

```python
from bouncer_engine import check
verdict: dict = check(text: str, budget_s: float = 10.0)
```
- Synchronous, pure: no global mutable state, no async, no disk writes.
- Dependencies: Python stdlib + `requests` only. Must run on Python 3.10+.
- Never raises on bad input or network errors: problems go to `errors`.
- Returns a dict valid against `verdict.schema.json`.

## Registry module API (implemented in Shelled, integrated by B)

```python
from bouncer_engine.registries import check_pypi, check_npm   # -> PackageInfo dict
from bouncer_engine.typosquat import typosquat_of               # -> dict | None
```
PackageInfo = {name, ecosystem, exists: bool|None, first_release: str|None (ISO date),
  latest_version: str|None, release_count: int|None, deprecated: bool, yanked: bool,
  has_install_scripts: bool|None, repo_url: str|None, weekly_downloads: int|None, error: str|None}
typosquat_of(name, ecosystem) -> {"target": str, "method": "edit_distance"|"separator"|"homoglyph"|"affix", "distance": int} | None
