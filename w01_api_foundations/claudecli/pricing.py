"""Token -> money. Prices come from data/pricing.csv, never from code.

Cost of one response (USD) =
      input_tokens                 * input price
    + output_tokens                * output price      (thinking tokens are billed as output
                                                         and are already inside output_tokens)
    + cache_creation_input_tokens  * cache-write price
    + cache_read_input_tokens      * cache-read price
  all divided by 1,000,000 (prices are per million tokens).

INR = USD * usd_inr (rate from config.yaml).
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from .config import PRICING_PATH

PER_MTOK = 1_000_000


@dataclass(frozen=True)
class ModelPrice:
    model_id: str
    input: float          # USD per million input tokens
    output: float         # USD per million output tokens
    cache_write: float    # USD per million tokens written to the 5-minute cache
    cache_read: float     # USD per million tokens read from cache
    last_checked: str


@dataclass(frozen=True)
class Usage:
    """Token counts for one API response (mirrors response.usage)."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_creation_input_tokens + other.cache_creation_input_tokens,
            self.cache_read_input_tokens + other.cache_read_input_tokens,
        )

    @classmethod
    def from_sdk(cls, usage: object) -> Usage:
        """Read an SDK usage object. Cache fields can be None, so treat None as 0."""
        def get(name: str) -> int:
            return int(getattr(usage, name, 0) or 0)

        return cls(get("input_tokens"), get("output_tokens"),
                   get("cache_creation_input_tokens"), get("cache_read_input_tokens"))


def _money(text: str) -> float:
    """Parse '$2.50', '2.5', '$0.10 ' etc. Strips anything that is not a digit or dot,
    because the course template had '$' signs and stray non-ASCII characters."""
    cleaned = re.sub(r"[^0-9.]", "", text or "")
    if not cleaned:
        raise ValueError(f"cannot read a price from {text!r}")
    return float(cleaned)


class PriceTable:
    """Loaded once at start-up; looked up per response."""

    def __init__(self, prices: dict[str, ModelPrice]):
        self._prices = prices

    @classmethod
    def from_csv(cls, path: Path = PRICING_PATH) -> PriceTable:
        prices: dict[str, ModelPrice] = {}
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                model_id = row["model_id"].strip()
                prices[model_id] = ModelPrice(
                    model_id=model_id,
                    input=_money(row["input_usd_per_mtok"]),
                    output=_money(row["output_usd_per_mtok"]),
                    cache_write=_money(row["cache_write_5m_usd_per_mtok"]),
                    cache_read=_money(row["cache_read_usd_per_mtok"]),
                    last_checked=row.get("last_checked", "").strip(),
                )
        return cls(prices)

    def get(self, model_id: str) -> ModelPrice | None:
        return self._prices.get(model_id)

    def models(self) -> list[str]:
        return sorted(self._prices)

    def cost_usd(self, model_id: str, usage: Usage) -> float | None:
        """None means 'model not in pricing.csv' - the CLI shows a warning instead of a wrong number."""
        price = self.get(model_id)
        if price is None:
            return None
        return (
            usage.input_tokens * price.input
            + usage.output_tokens * price.output
            + usage.cache_creation_input_tokens * price.cache_write
            + usage.cache_read_input_tokens * price.cache_read
        ) / PER_MTOK
