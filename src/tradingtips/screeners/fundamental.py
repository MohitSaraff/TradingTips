"""Fundamentals-based screeners."""

from __future__ import annotations

from statistics import median

from tradingtips.data.market import StockData
from tradingtips.screeners.base import Screener, register


def _positive(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) and value > 0 else None


@register
class PeBelowSectorMedian(Screener):
    """P/E below the median of same-sector stocks in the universe: cheaper than its peers."""

    name = "pe_below_sector_median"

    def __init__(self, min_peers: int = 3) -> None:
        self.min_peers = min_peers
        self._medians: dict[str, float] = {}

    def prepare(self, universe: dict[str, StockData]) -> None:
        by_sector: dict[str, list[float]] = {}
        for stock in universe.values():
            pe = _positive(stock.fundamentals.get("pe"))
            sector = stock.fundamentals.get("sector")
            if pe is not None and sector:
                by_sector.setdefault(sector, []).append(pe)
        self._medians = {
            sector: median(values)
            for sector, values in by_sector.items()
            if len(values) >= self.min_peers
        }

    def evaluate(self, stock: StockData) -> tuple[float, str] | None:
        pe = _positive(stock.fundamentals.get("pe"))
        sector = stock.fundamentals.get("sector")
        sector_median = self._medians.get(sector) if sector else None
        if pe is None or sector_median is None or pe >= sector_median:
            return None
        discount = 1 - pe / sector_median
        return discount, (
            f"P/E of {pe:.1f} is {discount:.0%} below the {sector} sector median "
            f"({sector_median:.1f})"
        )


@register
class PositiveRevenueGrowth(Screener):
    """Revenue grew year over year."""

    name = "positive_revenue_growth"

    def __init__(self, min_growth: float = 0.0) -> None:
        self.min_growth = min_growth

    def evaluate(self, stock: StockData) -> tuple[float, str] | None:
        growth = stock.fundamentals.get("revenue_growth")
        if not isinstance(growth, (int, float)) or growth <= self.min_growth:
            return None
        # 30%+ growth scores the maximum.
        return growth / 0.30, f"Revenue grew {growth:.1%} year over year"


@register
class LowDebt(Screener):
    """Debt-to-equity below a ceiling (Yahoo reports it as a percentage, e.g. 45 = 0.45x)."""

    name = "low_debt"

    def __init__(self, max_debt_to_equity: float = 100) -> None:
        self.max_debt_to_equity = max_debt_to_equity

    def evaluate(self, stock: StockData) -> tuple[float, str] | None:
        ratio = stock.fundamentals.get("debt_to_equity")
        if not isinstance(ratio, (int, float)) or ratio < 0 or ratio >= self.max_debt_to_equity:
            return None
        return 1 - ratio / self.max_debt_to_equity, (
            f"Debt-to-equity of {ratio / 100:.2f}x is below the "
            f"{self.max_debt_to_equity / 100:.2f}x limit"
        )
