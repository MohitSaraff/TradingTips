"""Run the configured screeners and combine their hits into ranked candidates."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tradingtips.data.market import StockData
from tradingtips.screeners.base import SCREENERS, Screener, ScreenHit


@dataclass
class Candidate:
    """A stock that passed enough screens to be worth researching."""

    ticker: str
    price: float | None
    price_date: str | None
    hits: list[ScreenHit] = field(default_factory=list)
    fundamentals: dict[str, Any] = field(default_factory=dict)
    news: list[str] = field(default_factory=list)

    @property
    def score(self) -> float:
        return sum(hit.score for hit in self.hits)

    @property
    def reasons(self) -> list[str]:
        return [hit.reason for hit in self.hits]

    @property
    def screens(self) -> list[str]:
        return [hit.screener for hit in self.hits]


def build_screeners(specs: list[dict[str, Any]]) -> list[Screener]:
    """Instantiate screeners from config entries like ``{"name": ..., "params": {...}}``."""
    screeners = []
    for spec in specs:
        name = spec.get("name")
        if name not in SCREENERS:
            raise ValueError(
                f"Unknown screener {name!r}. Available: {', '.join(sorted(SCREENERS))}"
            )
        screeners.append(SCREENERS[name](**spec.get("params", {})))
    return screeners


def run_screens(
    universe: dict[str, StockData],
    screeners: list[Screener],
    min_screens_passed: int = 1,
    top_n: int | None = None,
) -> list[Candidate]:
    """Rank stocks by number of screens passed, then by total signal strength."""
    candidates: dict[str, Candidate] = {}
    for screener in screeners:
        for hit in screener.run(universe):
            stock = universe[hit.ticker]
            candidate = candidates.setdefault(
                hit.ticker,
                Candidate(hit.ticker, stock.last_close, stock.last_date, [], stock.fundamentals),
            )
            candidate.hits.append(hit)

    ranked = sorted(
        (c for c in candidates.values() if len(c.hits) >= min_screens_passed),
        key=lambda c: (-len(c.hits), -c.score, c.ticker),
    )
    return ranked if top_n is None else ranked[: max(int(top_n), 0)]
