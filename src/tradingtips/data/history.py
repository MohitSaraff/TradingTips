"""Dated fundamentals: what was publicly known about a company on a given past day.

Built from Yahoo's earnings history (reported EPS with its announcement date) and its income
statements and balance sheets. Every figure carries the first day on which the screens could
have used it, so a backtest never sees a result before it was announced.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

IST = "Asia/Kolkata"
REVENUE_ROWS = ("Total Revenue", "Operating Revenue")
# A figure is usable from the trading day after its announcement (results often come out
# after the market has closed).
USABLE_AFTER = pd.Timedelta(days=1)
# Statements carry no announcement date of their own: use the first earnings announcement
# after the period ends, or assume this delay when there is none.
ASSUMED_REPORTING_DELAY = pd.Timedelta(days=60)
MAX_REPORTING_DELAY = pd.Timedelta(days=120)
TRAILING_WINDOW = pd.Timedelta(days=400)  # the four quarters of a trailing year
QUARTERLY_GROWTH_MAX_AGE = pd.Timedelta(days=200)
YEAR_AGO = (pd.Timedelta(days=350), pd.Timedelta(days=380))


def build_history(
    earnings: pd.DataFrame | None,
    income: pd.DataFrame | None = None,
    quarterly_income: pd.DataFrame | None = None,
    balance: pd.DataFrame | None = None,
    quarterly_balance: pd.DataFrame | None = None,
) -> dict[str, list]:
    """Turn yfinance frames into JSON-friendly lists of ``[usable_from, value, ...]`` events."""
    announced = _announcements(earnings)
    dates = pd.DatetimeIndex(sorted(announced))

    eps = [[_iso(day + USABLE_AFTER), value] for day, value in sorted(announced.items())]

    growth: list[list] = []
    quarterly = _row(quarterly_income, REVENUE_ROWS)
    for end, value in quarterly.items():
        year_ago = quarterly[
            (quarterly.index >= end - YEAR_AGO[1]) & (quarterly.index <= end - YEAR_AGO[0])
        ]
        if len(year_ago) and year_ago.iloc[0] > 0:
            growth.append(
                [_iso(_usable_from(end, dates)), float(value / year_ago.iloc[0] - 1), "q"]
            )
    annual = _row(income, REVENUE_ROWS)
    for previous, (end, value) in zip(annual, list(annual.items())[1:], strict=False):
        if previous > 0:
            growth.append([_iso(_usable_from(end, dates)), float(value / previous - 1), "a"])

    leverage: dict[str, float] = {}
    for sheet in (balance, quarterly_balance):
        debt, equity = _row(sheet, ("Total Debt",)), _row(sheet, ("Stockholders Equity",))
        for end in debt.index.intersection(equity.index):
            if equity[end] > 0:
                leverage[_iso(_usable_from(end, dates))] = float(debt[end] / equity[end] * 100)

    return {
        "eps": eps,
        "revenue_growth": sorted(growth, key=lambda event: (event[0], event[2] == "q")),
        "debt_to_equity": [[day, value] for day, value in sorted(leverage.items())],
    }


def fundamentals_as_of(history: dict[str, list], day: pd.Timestamp, price: float) -> dict[str, Any]:
    """P/E, revenue growth and debt-to-equity as known after the close on ``day``.

    A value that could not have been known yet is simply absent.
    """
    today = _iso(day)
    out: dict[str, Any] = {}

    earliest = _iso(day - TRAILING_WINDOW)
    quarters = [value for usable, value in history.get("eps", []) if earliest < usable <= today]
    if len(quarters) >= 4:
        trailing_eps = sum(quarters[-4:])
        if trailing_eps > 0 and price > 0:
            out["pe"] = price / trailing_eps

    growth = [event for event in history.get("revenue_growth", []) if event[0] <= today]
    if growth:
        recent = _iso(day - QUARTERLY_GROWTH_MAX_AGE)
        quarterly = [event for event in growth if event[2] == "q" and event[0] > recent]
        annual = [event for event in growth if event[2] == "a"]
        out["revenue_growth"] = (quarterly or annual or growth)[-1][1]

    leverage = [value for usable, value in history.get("debt_to_equity", []) if usable <= today]
    if leverage:
        out["debt_to_equity"] = leverage[-1]
    return out


def _announcements(earnings: pd.DataFrame | None) -> dict[pd.Timestamp, float]:
    """Reported EPS keyed by the (Indian) calendar day it was announced."""
    if earnings is None or earnings.empty or "Reported EPS" not in earnings.columns:
        return {}
    reported = earnings["Reported EPS"].dropna()
    index = pd.DatetimeIndex(reported.index)
    if index.tz is not None:
        index = index.tz_convert(IST).tz_localize(None)
    return {day.normalize(): float(value) for day, value in zip(index, reported, strict=True)}


def _row(frame: pd.DataFrame | None, names: tuple[str, ...]) -> pd.Series:
    """One statement line as a date-sorted series (statement columns are period ends)."""
    if frame is not None and not frame.empty:
        for name in names:
            if name in frame.index:
                series = frame.loc[name].dropna().astype(float)
                series.index = pd.DatetimeIndex(series.index)
                return series.sort_index()
    return pd.Series(dtype=float, index=pd.DatetimeIndex([]))


def _usable_from(period_end: pd.Timestamp, announcements: pd.DatetimeIndex) -> pd.Timestamp:
    later = announcements[
        (announcements > period_end) & (announcements <= period_end + MAX_REPORTING_DELAY)
    ]
    announced = later[0] if len(later) else period_end + ASSUMED_REPORTING_DELAY
    return announced + USABLE_AFTER


def _iso(day: pd.Timestamp) -> str:
    return pd.Timestamp(day).strftime("%Y-%m-%d")
