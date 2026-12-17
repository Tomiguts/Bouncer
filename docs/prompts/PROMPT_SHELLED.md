# Prompt para Shelled (módulo de registros + typosquat)

Pega esto en Shelled. Guarda el link de la sesión y anota en docs/SHELLED_NOTES.md qué funcionó y qué falló.

---
Build a small pure-Python package with two modules. Stdlib + `requests` only (no httpx, no async, no other deps). Python 3.10+. Functions must never raise: put problems in an `error` field.

Module `registries.py`:
- `check_pypi(name: str, timeout: float = 3.0) -> dict` using `https://pypi.org/pypi/<name>/json`.
- `check_npm(name: str, timeout: float = 3.0) -> dict` using `https://registry.npmjs.org/<name>` (handle scoped names like `@org/pkg`, URL-encode the slash) and weekly downloads from `https://api.npmjs.org/downloads/point/last-week/<name>`.
- Both return exactly: {name, ecosystem ("pypi"|"npm"), exists (bool, or None if the request failed), first_release (ISO date or None), latest_version, release_count, deprecated (bool), yanked (bool, latest release), has_install_scripts (npm: true if latest version has preinstall/install/postinstall; pypi: None), repo_url, weekly_downloads (int or None), error (str or None)}.
- HTTP 404 means exists=False. Timeouts or 5xx mean exists=None with error set.

Module `typosquat.py`:
- `typosquat_of(name: str, ecosystem: str, top: list[str]) -> dict | None`.
- Returns the closest popular package if `name` is not itself in `top` and: Damerau-Levenshtein distance <= 2 (<= 1 for names shorter than 6), or same name after removing/swapping `-`, `_`, `.`, or a homoglyph swap (0/o, 1/l/i, rn/m, vv/w), or a popular name plus a common affix (`-dev`, `-python`, `py-`, `-js`, `node-`, `-utils`, `-lib`).
- Output: {"target": str, "method": "edit_distance"|"separator"|"homoglyph"|"affix", "distance": int}. Prefer the most popular target (list order = popularity).
- Normalize names first (lowercase; for pypi also PEP 503 normalization).

Tests with pytest and recorded JSON fixtures (no network in tests). Examples that must pass:
- typosquat_of("reqeusts", "pypi", ["requests", ...]) -> target "requests", method "edit_distance".
- typosquat_of("expresss", "npm", ["express", ...]) -> target "express".
- typosquat_of("requests", "pypi", ["requests"]) -> None.
- check_pypi on a 404 fixture -> exists False.
Run the tests and show the results.
