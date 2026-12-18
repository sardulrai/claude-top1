"""Re-price one day's log, per model, to check the cost meter against the Claude Console.

    uv run python scripts/meter_from_logs.py 2026-12-18

How to do the acceptance check ("meter within 2% of Console usage"):
  1. Run a session (or scripts/benchmark.py) on a day with no other API traffic for this key.
  2. Run this script for that date.
  3. Console -> Usage / Cost, same day, same workspace: compare tokens and USD per model.
     error % = |meter - console| / console * 100. Record both numbers in RESULTS.md.
Note: the Console shows UTC days; logs are named by local date (IST = UTC+5:30), so pick a
quiet window or compare at hourly granularity around midnight.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

WEEK_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEEK_DIR))

from claudecli.pricing import PriceTable, Usage


def main(day: str) -> None:
    path = WEEK_DIR / "logs" / f"{day}.jsonl"
    prices = PriceTable.from_csv()
    usage: dict[str, Usage] = defaultdict(Usage)
    calls: Counter[str] = Counter()
    for line in path.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec.get("event") == "response":
            model = rec["served_model"]
            usage[model] = usage[model] + Usage(**rec["usage"])
            calls[model] += 1
    total = 0.0
    print(f"{'model':<20}{'calls':>6}{'input':>10}{'cache_w':>10}{'cache_r':>10}{'output':>10}{'USD':>10}")
    for model, u in sorted(usage.items()):
        cost = prices.cost_usd(model, u) or 0.0
        total += cost
        print(f"{model:<20}{calls[model]:>6}{u.input_tokens:>10,}{u.cache_creation_input_tokens:>10,}"
              f"{u.cache_read_input_tokens:>10,}{u.output_tokens:>10,}{cost:>10.5f}")
    print(f"{'TOTAL':<66}{total:>10.5f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else __import__("datetime").date.today().isoformat())
