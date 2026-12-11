"""Hypothetical performance of ledger suggestions versus the Nifty 50."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from tradingtips.disclaimer import with_disclaimer
from tradingtips.ledger.ledger import Suggestion

COLUMNS = [
    "date",
    "ticker",
    "days_held",
    "entry_price",
    "current_price",
    "return",
    "benchmark_return",
    "excess_return",
]


@dataclass
class PerformanceReport:
    positions: pd.DataFrame  # one row per suggestion that could be priced
    unpriced: list[str]  # tickers with no current price
    as_of: str | None = None

    @property
    def count(self) -> int:
        return len(self.positions)

    @property
    def average_return(self) -> float | None:
        return _mean(self.positions, "return")

    @property
    def average_benchmark_return(self) -> float | None:
        return _mean(self.positions, "benchmark_return")

    @property
    def average_excess_return(self) -> float | None:
        return _mean(self.positions, "excess_return")

    @property
    def win_rate(self) -> float | None:
        """Share of suggestions with a positive return."""
        return float((self.positions["return"] > 0).mean()) if self.count else None

    @property
    def beat_benchmark_rate(self) -> float | None:
        """Share of suggestions that did better than the Nifty 50 over the same period."""
        return float((self.positions["excess_return"] > 0).mean()) if self.count else None


def _mean(frame: pd.DataFrame, column: str) -> float | None:
    return float(frame[column].mean()) if len(frame) else None


def _last_close(frame: pd.DataFrame | None) -> tuple[float, pd.Timestamp] | None:
    if frame is None or frame.empty:
        return None
    closes = frame["Close"].dropna()
    if closes.empty:
        return None
    return float(closes.iloc[-1]), closes.index[-1]


def build_report(
    suggestions: list[Suggestion],
    prices: dict[str, pd.DataFrame],
    benchmark: pd.DataFrame | None,
) -> PerformanceReport:
    """Mark every suggestion to the latest close and compare with the benchmark.

    Each suggestion is treated as an equal-sized hypothetical purchase at the recorded closing
    price, held until the latest close. Costs, taxes and dividends are ignored.
    """
    bench = _last_close(benchmark)
    rows = []
    unpriced: list[str] = []
    for suggestion in suggestions:
        latest = _last_close(prices.get(suggestion.ticker))
        if latest is None or bench is None or suggestion.entry_price <= 0:
            unpriced.append(suggestion.ticker)
            continue
        price, price_date = latest
        # Rounded so float noise on an unchanged price is not counted as a gain or loss.
        stock_return = round(price / suggestion.entry_price - 1, 6) + 0.0
        bench_return = round(bench[0] / suggestion.benchmark_entry - 1, 6) + 0.0
        rows.append(
            {
                "date": suggestion.date,
                "ticker": suggestion.ticker,
                "days_held": (price_date - pd.Timestamp(suggestion.date)).days,
                "entry_price": suggestion.entry_price,
                "current_price": price,
                "return": stock_return,
                "benchmark_return": bench_return,
                "excess_return": round(stock_return - bench_return, 6) + 0.0,
            }
        )
    return PerformanceReport(
        positions=pd.DataFrame(rows, columns=COLUMNS),
        unpriced=sorted(set(unpriced)),
        as_of=bench[1].strftime("%Y-%m-%d") if bench else None,
    )


def format_report(report: PerformanceReport) -> str:
    """Render the report as plain text, wrapped in the disclaimer."""
    lines = ["📒 TradingTips paper-trading report"]
    if report.as_of:
        lines.append(f"Prices as of {report.as_of}")
    lines.append("")

    if not report.count:
        lines.append("No suggestions with price data yet. Run the daily pipeline first.")
    else:
        lines.append(
            f"{'Date':<11}{'Ticker':<16}{'Days':>5}{'Entry':>11}{'Now':>11}"
            f"{'Return':>9}{'Nifty':>9}{'Excess':>9}"
        )
        for row in report.positions.itertuples(index=False):
            lines.append(
                f"{row.date:<11}{row.ticker:<16}{row.days_held:>5}{row.entry_price:>11,.2f}"
                f"{row.current_price:>11,.2f}{row[5]:>+9.1%}{row.benchmark_return:>+9.1%}"
                f"{row.excess_return:>+9.1%}"
            )
        lines += [
            "",
            f"Suggestions tracked:        {report.count}",
            f"Average return:             {report.average_return:+.2%}",
            f"Average Nifty 50 return:    {report.average_benchmark_return:+.2%}",
            f"Average excess return:      {report.average_excess_return:+.2%}",
            f"Suggestions in profit:      {report.win_rate:.0%}",
            f"Suggestions beating Nifty:  {report.beat_benchmark_rate:.0%}",
            "",
            "How to read this: each suggestion is a pretend equal-sized purchase at the close on "
            "the day it was suggested, held until now. 'Excess' is its return minus what the "
            "Nifty 50 did over the same days. Brokerage, taxes and dividends are ignored. A few "
            "weeks of data proves nothing; look for a consistent edge over many months.",
        ]
    if report.unpriced:
        lines += ["", f"No current price for: {', '.join(report.unpriced)}"]
    return with_disclaimer("\n".join(lines))
