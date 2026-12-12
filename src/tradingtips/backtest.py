"""Replay the screens over past trading days to see how the shortlists would have done.

Prices are replayed exactly: on each past day the screens only see closes up to that day.
P/E, revenue growth and debt come from dated fundamentals (``data.history``) where available,
so each day only sees results that had been announced by then. A stock without that history
falls back to today's values, with P/E rescaled by the price on that day.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import Any

import pandas as pd

from tradingtips.data.history import fundamentals_as_of
from tradingtips.data.market import StockData
from tradingtips.disclaimer import with_disclaimer
from tradingtips.screeners import build_screeners, run_screens

log = logging.getLogger(__name__)

DATED_FIELDS = ("pe", "revenue_growth", "debt_to_equity")
# Price history needed before the first replayed day (the 200-day average, plus holidays).
WARMUP = pd.Timedelta(days=330)
DEFAULT_HORIZONS = (5, 10, 20)  # trading days: about 1 week, 2 weeks, 1 month
PICK_COLUMNS = ["date", "ticker", "entry_price", "screens"]


@dataclass
class BacktestResult:
    picks: pd.DataFrame  # one row per replayed suggestion, with returns per horizon
    horizons: tuple[int, ...]
    start: str | None
    end: str | None
    days: int
    stocks: int = 0
    dated_stocks: int = 0  # stocks replayed with dated (not today's) fundamentals
    short_stocks: int = 0  # stocks whose prices start too late to cover the whole replay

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


def _as_of(
    stock: StockData,
    closes: pd.Series,
    day: pd.Timestamp,
    history: dict[str, list] | None = None,
) -> StockData | None:
    """The stock as the screens would have seen it after the close on ``day``."""
    if day not in closes.index:
        return None
    fundamentals = dict(stock.fundamentals)
    price = float(closes.loc[day])
    if history:
        for name in DATED_FIELDS:
            fundamentals.pop(name, None)
        fundamentals.update(fundamentals_as_of(history, day, price))
    else:
        pe = fundamentals.get("pe")
        if isinstance(pe, (int, float)) and closes.iloc[-1] > 0:
            fundamentals["pe"] = pe * price / float(closes.iloc[-1])
    return replace(stock, prices=stock.prices[stock.prices.index <= day], fundamentals=fundamentals)


def _trusted(history: dict[str, list], stock: StockData, closes: pd.Series) -> dict[str, list]:
    """Drop an EPS history whose latest P/E is far from the one Yahoo itself reports."""
    reported = stock.fundamentals.get("pe")
    if closes.empty or not isinstance(reported, (int, float)) or reported <= 0:
        return history
    dated = fundamentals_as_of(history, closes.index[-1], float(closes.iloc[-1])).get("pe")
    if dated is None or 0.5 <= dated / reported <= 2:
        return history
    log.warning(
        "Ignoring EPS history for %s: P/E %.0f vs Yahoo %.0f", stock.ticker, dated, reported
    )
    return {**history, "eps": []}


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
    histories: dict[str, dict[str, list]] | None = None,
) -> BacktestResult:
    """Replay the configured screens on every trading day of the last ``months`` months.

    A stock is picked at most once per ``ledger_cooldown_days``, as in the live ledger. Each
    pick is a pretend purchase at that day's close, measured N trading days later against the
    Nifty 50 and against the average stock in the universe over the same days.

    ``histories`` maps tickers to dated fundamentals from ``MarketData.get_fundamental_history``.
    """
    bench = _closes(benchmark)
    if bench.empty:
        raise RuntimeError("No Nifty 50 prices available for the backtest.")
    closes = {ticker: _closes(stock.prices) for ticker, stock in universe.items()}
    days = bench.index[bench.index > bench.index[-1] - pd.DateOffset(months=months)]
    if bench.index[0] > days[0] - WARMUP:
        raise RuntimeError(
            f"Price history starts {bench.index[0]:%Y-%m-%d}, too late to replay {months} months."
        )
    short = sum(series.empty or series.index[0] > days[0] - WARMUP for series in closes.values())
    histories = {
        ticker: _trusted(history, universe[ticker], closes[ticker])
        for ticker, history in (histories or {}).items()
        if ticker in universe and any(history.values())
    }
    position = {day: i for i, day in enumerate(bench.index)}
    cooldown = timedelta(days=max(int(config.get("ledger_cooldown_days", 30)), 1))
    last_picked: dict[str, pd.Timestamp] = {}
    rows = []

    for day in days:
        snapshot = {}
        for ticker, stock in universe.items():
            seen = _as_of(stock, closes[ticker], day, histories.get(ticker))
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
        stocks=len(universe),
        dated_stocks=len(histories),
        short_stocks=int(short),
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
        lines.append(f"No stock passed the screens in this period.{_short_note(result)}")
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
            f"Limits: {_fundamentals_note(result)}{_short_note(result)} "
            "The universe is today's list of stocks, not the list as it was then. "
            "Brokerage and taxes are ignored. A few months and a "
            "few dozen picks cannot prove an edge; a good or bad result here can easily be luck.",
        ]
    return with_disclaimer("\n".join(lines))


def _short_note(result: BacktestResult) -> str:
    if not result.short_stocks:
        return ""
    return (
        f" {result.short_stocks} of {result.stocks} stocks have too little price history for "
        "the whole period and only take part once they have enough."
    )


def _fundamentals_note(result: BacktestResult) -> str:
    dated = (
        "P/E, revenue growth and debt come from Yahoo's dated earnings and statements, so each "
        "day only uses results that had already been announced."
    )
    current = (
        "Yahoo has no past fundamentals, so revenue growth and debt are today's values and P/E "
        "is today's P/E rescaled to the past price. That lets a little hindsight into the "
        "fundamental screens."
    )
    if not result.dated_stocks:
        return f"Prices are replayed exactly. {current}"
    if result.dated_stocks >= result.stocks:
        return f"Prices are replayed exactly. {dated}"
    return (
        f"Prices are replayed exactly. For {result.dated_stocks} of {result.stocks} stocks: "
        f"{dated} For the rest: {current}"
    )
