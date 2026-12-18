"""Refresh the bundled popularity snapshots from public download rankings."""
import ast
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

DATA = Path(__file__).resolve().parents[1] / "engine/bouncer_engine/data"
PYPI = "https://hugovk.dev/top-pypi-packages/top-pypi-packages.min.json"
NPM = "https://raw.githubusercontent.com/wooorm/npm-high-impact/main/lib/top-download.js"


def refresh(item):
    eco, url = item
    response = requests.get(url, timeout=3)
    response.raise_for_status()
    if eco == "pypi":
        names = [row["project"] for row in response.json()["rows"]]
    else:
        names = ast.literal_eval(response.text.split("=", 1)[1].strip().rstrip(";"))
    names = list(dict.fromkeys(names))[:5000]
    if len(names) != 5000:
        raise ValueError(f"Incomplete {eco} source")
    dest = DATA / f"top_{eco}.json"
    dest.write_text(json.dumps(dict(source=url, packages=names), indent=2) + "\n", encoding="utf-8")
    return eco, len(names)


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        print(list(pool.map(refresh, (("pypi", PYPI), ("npm", NPM)))))
