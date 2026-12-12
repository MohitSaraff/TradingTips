"""Screener interface and registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from tradingtips.data.market import StockData


@dataclass(frozen=True)
class ScreenHit:
    """A ticker that passed a screen. Higher ``score`` means a stronger signal (0-1 scale)."""

    ticker: str
    screener: str
    score: float
    reason: str


class Screener(ABC):
    """A filter over the stock universe.

    Subclasses implement :meth:`evaluate` for a single stock; cross-sectional screens (ones
    that compare a stock with its peers) can override :meth:`prepare` to precompute statistics.
    """

    name: str = ""

    def prepare(self, universe: dict[str, StockData]) -> None:  # noqa: B027
        """Hook to compute universe-wide statistics before stocks are evaluated."""

    @abstractmethod
    def evaluate(self, stock: StockData) -> tuple[float, str] | None:
        """Return ``(score, reason)`` if the stock passes, else ``None``."""

    def run(self, universe: dict[str, StockData]) -> list[ScreenHit]:
        """Return the tickers that pass, ranked strongest signal first."""
        self.prepare(universe)
        hits = []
        for ticker, stock in universe.items():
            outcome = self.evaluate(stock)
            if outcome is not None:
                score, reason = outcome
                hits.append(ScreenHit(ticker, self.name, max(0.0, min(1.0, score)), reason))
        return sorted(hits, key=lambda h: (-h.score, h.ticker))


SCREENERS: dict[str, type[Screener]] = {}


def register(cls: type[Screener]) -> type[Screener]:
    """Class decorator that makes a screener available by name in the config file."""
    if not cls.name:
        raise ValueError(f"{cls.__name__} must define a name")
    SCREENERS[cls.name] = cls
    return cls
