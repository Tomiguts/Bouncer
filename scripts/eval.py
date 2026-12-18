"""Run labeled cases against live public registry metadata."""
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from bouncer_engine import check


def main():
    cases = json.loads((ROOT / "tests/eval_cases.json").read_text(encoding="utf-8"))
    times = []
    failures = []
    false_blocks = 0
    for case in cases:
        result = check(case["text"])
        times.append(result["total_latency_ms"])
        item = next((f for f in result["findings"] if f["name"] == case["name"]), {})
        actual = item.get("verdict")
        codes = [r["code"] for r in item.get("reasons", [])]
        if actual != case["verdict"] or ("code" in case and case["code"] not in codes):
            failures.append(dict(case=case, actual=actual, codes=codes, errors=result["errors"]))
        false_blocks += case["verdict"] == "ALLOW" and actual == "BLOCK"
    print(json.dumps(dict(correct=len(cases)-len(failures), total=len(cases),
                          false_blocks=false_blocks, p50_ms=statistics.median(times),
                          p95_ms=sorted(times)[math.ceil(len(times)*0.95)-1], failures=failures), indent=2))
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
