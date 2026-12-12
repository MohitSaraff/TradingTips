"""Replay the screens over past trading days to see how the shortlists would have done.

Prices are replayed exactly: on each past day the screens only see closes up to that day.
Yahoo does not provide past fundamentals, so revenue growth, debt and sector are today's
values, and P/E is today's P/E rescaled by the price on that day (i.e. earnings held constant).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import Any

import pandas as pd

from tradingtips.data.market import StockData
from tradingtips.disclaimer import with_disclaimer
from tradingtips.screeners import build_screeners, run_screens

DEFAULT_HORIZONS = (5, 10, 20)  # trading days: about 1 week, 2 weeks, 1 month
PICK_COLUMNS = ["date", "ticker", "entry_price", "screens"]


@dataclass
class BacktestResult:
    picks: pd.DataFrame  # one row per replayed suggestion, with returns per horizon
    horizons: tuple[int, ...]
    start: str | None
    end: str | None
    days: int

    def summary(self) -> pd.DataFrame:
        """One row per horizon, using only picks old enough to have that many days of prices."""
        rows = []
        for horizon in self.horizons:
            done = self.picks.dropna(subset=[f"return_{horizon}d"])
            if done.empty:
                rows.append({"horizon": horizon, "picks": 0})
                continue
            stock = done[f"return_{horizon}d"]
            nifty = done[f"nifty_{horizon}d"]
            average = done[f"average_stock_{horizon}d"]
            rows.append(
                {
                    "horizon": horizon,
                    "picks": len(done),
                    "return": stock.mean(),
                    "nifty": nifty.mean(),
                    "average_stock": average.mean(),
                    "in_profit": (stock > 0).mean(),
                    "beat_nifty": (stock > nifty).mean(),
                    "beat_average_stock": (stock > average).mean(),
                }
            )
        return pd.DataFrame(rows)


def _closes(frame: pd.DataFrame | None) -> pd.Series:
    if frame is None or frame.empty:
        return pd.Series(dtype=float)
    return frame["Close"].dropna()


def _as_of(stock: StockData, closes: pd.Series, day: pd.Timestamp) -> StockData | None:
    """The stock as the screens would have seen it after the close on ``day``."""
    if day not in closes.index:
        return None
    fundamentals = dict(stock.fundamentals)
    pe = fundamentals.get("pe")
    if isinstance(pe, (int, float)) and closes.iloc[-1] > 0:
        fundamentals["pe"] = pe * float(closes.loc[day]) / float(closes.iloc[-1])
    return replace(stock, prices=stock.prices[stock.prices.index <= day], fundamentals=fundamentals)


def _change(closes: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> float | None:
    if start not in closes.index or end not in closes.index or closes.loc[start] <= 0:
        return None
    return float(closes.loc[end] / closes.loc[start] - 1)


def run_backtest(
    universe: dict[str, StockData],
    benchmark: pd.DataFrame | None,
    config: dict[str, Any],
    months: int = 3,
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
) -> BacktestResult:
    """Replay the configured screens on every trading day of the last ``months`` months.

    A stock is picked at most once per ``ledger_cooldown_days``, as in the live ledger. Each
    pick is a pretend purchase at that day's close, measured N trading days later against the
    Nifty 50 and against the average stock in the universe over the same days.
    """
    bench = _closes(benchmark)
    if bench.empty:
        raise RuntimeError("No Nifty 50 prices available for the backtest.")
    closes = {ticker: _closes(stock.prices) for ticker, stock in universe.items()}
    days = bench.index[bench.index > bench.index[-1] - pd.DateOffset(months=months)]
    position = {day: i for i, day in enumerate(bench.index)}
    cooldown = timedelta(days=max(int(config.get("ledger_cooldown_days", 30)), 1))
    last_picked: dict[str, pd.Timestamp] = {}
    rows = []

    for day in days:
        snapshot = {}
        for ticker, stock in universe.items():
            seen = _as_of(stock, closes[ticker], day)
            if seen is not None:
                snapshot[ticker] = seen
        candidates = run_screens(
            snapshot,
            build_screeners(config.get("screeners", [])),
            min_screens_passed=int(config.get("min_screens_passed", 1)),
            top_n=config.get("top_n"),
        )
        for candidate in candidates:
            previous = last_picked.get(candidate.ticker)
            if previous is not None and day - previous < cooldown:
                continue
            last_picked[candidate.ticker] = day
            row: dict[str, Any] = {
                "date": day.strftime("%Y-%m-%d"),
                "ticker": candidate.ticker,
                "entry_price": candidate.price,
                "screens": ";".join(candidate.screens),
            }
            for horizon in horizons:
                index = position[day] + horizon
                end = bench.index[index] if index < len(bench.index) else None
                stock_return = _change(closes[candidate.ticker], day, end) if end else None
                peers = [_change(series, day, end) for series in closes.values()] if end else []
                peers = [value for value in peers if value is not None]
                complete = stock_return is not None and peers
                row[f"return_{horizon}d"] = stock_return if complete else None
                row[f"nifty_{horizon}d"] = _change(bench, day, end) if complete else None
                row[f"average_stock_{horizon}d"] = sum(peers) / len(peers) if complete else None
            rows.append(row)

    columns = PICK_COLUMNS + [
        f"{name}_{h}d" for h in horizons for name in ("return", "nifty", "average_stock")
    ]
    picks = pd.DataFrame(rows, columns=columns)
    for column in columns[len(PICK_COLUMNS) :]:
        picks[column] = picks[column].astype(float)
    return BacktestResult(
        picks=picks,
        horizons=tuple(horizons),
        start=days[0].strftime("%Y-%m-%d") if len(days) else None,
        end=days[-1].strftime("%Y-%m-%d") if len(days) else None,
        days=len(days),
    )


def format_backtest(result: BacktestResult) -> str:
    """Render the backtest as plain text, wrapped in the disclaimer."""
    lines = [
        "🔁 TradingTips backtest",
        f"Screens replayed on {result.days} trading days, {result.start} to {result.end}",
        f"Picks (each stock at most once per cooldown period): {len(result.picks)}",
        "",
    ]
    if result.picks.empty:
        lines.append("No stock passed the screens in this period.")
    else:
        lines.append(
            f"{'Held':<9}{'Picks':>6}{'Picks avg':>11}{'Nifty 50':>10}{'Avg stock':>11}"
            f"{'In profit':>11}{'Beat Nifty':>12}{'Beat avg':>10}"
        )
        for row in result.summary().itertuples(index=False):
            label = f"{row.horizon} days"
            if not row.picks:
                lines.append(f"{label:<9}{0:>6}   (no pick is old enough yet)")
                continue
            lines.append(
                f"{label:<9}{row.picks:>6}{row[2]:>+11.2%}{row.nifty:>+10.2%}"
                f"{row.average_stock:>+11.2%}{row.in_profit:>11.0%}{row.beat_nifty:>12.0%}"
                f"{row.beat_average_stock:>10.0%}"
            )
        lines += [
            "",
            "How to read this: 'Held' is in trading days (5 is about a week, 20 about a month). "
            "Each pick is a pretend purchase at the close on the day it was shortlisted. "
            "'Avg stock' is the average return of every stock in the universe over the same "
            "days, which is the fairest comparison: the picks only show skill if they beat it.",
            "",
            "Limits: prices are replayed exactly, but Yahoo has no past fundamentals, so revenue "
            "growth and debt are today's values and P/E is today's P/E rescaled to the past "
            "price. That lets a little hindsight into the fundamental screens. Brokerage and "
            "taxes are ignored. A few months and a few dozen picks cannot prove an edge; a good "
            "or bad result here can easily be luck.",
        ]
    return with_disclaimer("\n".join(lines))
