"""Pure calculations behind the website: per-stock snapshots, live signals and replay stats.

Everything here works on plain DataFrames and dicts so it can be tested without a network.
"""

from __future__ import annotations

import math
from datetime import datetime, time
from typing import Any

import numpy as np
import pandas as pd
from ta.momentum import RSIIndicator

from tradingtips.data.market import IST
from tradingtips.swing import MARKET_WINDOW, SETUP_LABELS, SwingScan, SwingSetup, levels

MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)
SESSION_MINUTES = 375
BREAKOUT_VOLUME = 1.5
APPROACH_PCT = 0.02
YEAR = 252


def clean(value: Any) -> Any:
    """Make a value JSON-safe: numpy scalars to Python, NaN and infinity to None."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        value = float(value)
        return value if math.isfinite(value) else None
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return value


def symbol(ticker: str) -> str:
    return ticker.removesuffix(".NS")


def _pct(now: float, then: float) -> float | None:
    if not (math.isfinite(now) and math.isfinite(then)) or then <= 0:
        return None
    return now / then - 1


def stock_snapshot(frame: pd.DataFrame) -> dict[str, Any] | None:
    """Where a stock stands at its latest close: trend, levels, momentum and volume."""
    prices = frame.dropna(subset=["Open", "High", "Low", "Close"])
    if len(prices) < 30:
        return None
    table = levels(prices)
    close, high, low, volume = (prices[c] for c in ("Close", "High", "Low", "Volume"))
    last = float(close.iloc[-1])
    sma20 = close.rolling(20).mean()
    year_high = float(high.tail(YEAR).max())
    year_low = float(low.tail(YEAR).min())
    row = table.iloc[-1]
    sma50, sma200 = float(row["sma50"]), float(row["sma200"])
    # The levels tomorrow's session is measured against.
    next_resistance = float(high.rolling(20).max().iloc[-1])
    usual_volume = float(volume.rolling(20).mean().iloc[-1])
    rsi = RSIIndicator(close, window=14).rsi().iloc[-1]

    def back(days: int) -> float:
        return float(close.iloc[-1 - days]) if len(close) > days else float("nan")

    return clean(
        {
            "date": prices.index[-1].strftime("%Y-%m-%d"),
            "close": last,
            "prev_close": back(1),
            "change": _pct(last, back(1)),
            "change_1w": _pct(last, back(5)),
            "change_1m": _pct(last, back(21)),
            "change_3m": _pct(last, back(63)),
            "change_1y": _pct(last, back(YEAR)),
            "high_52w": year_high,
            "low_52w": year_low,
            "from_high": _pct(last, year_high),
            "sma20": float(sma20.iloc[-1]),
            "sma50": sma50,
            "sma200": sma200,
            "uptrend": bool(last > sma50 > sma200),
            "rsi": float(rsi) if pd.notna(rsi) else None,
            "volume": float(volume.iloc[-1]),
            "usual_volume": usual_volume,
            "volume_ratio": float(row["volume_ratio"]),
            "resistance": float(row["resistance"]),
            "support": float(row["support"]),
            "next_resistance": next_resistance,
            "to_resistance": _pct(next_resistance, last),
        }
    )


def market_summary(benchmark: pd.DataFrame | None) -> dict[str, Any]:
    """The Nifty 50 at its latest close and whether it is above its 50-day average."""
    if benchmark is None or benchmark.empty:
        return {"available": False}
    closes = benchmark["Close"].dropna()
    if len(closes) < MARKET_WINDOW + 1:
        return {"available": False}
    sma = closes.rolling(MARKET_WINDOW).mean()
    last = float(closes.iloc[-1])
    return clean(
        {
            "available": True,
            "date": closes.index[-1].strftime("%Y-%m-%d"),
            "close": last,
            "change": _pct(last, float(closes.iloc[-2])),
            "sma50": float(sma.iloc[-1]),
            "up": bool(last > sma.iloc[-1]),
            "change_1m": _pct(last, float(closes.iloc[-22])) if len(closes) > 22 else None,
        }
    )


def setup_dict(setup: SwingSetup, rank: int) -> dict[str, Any]:
    return clean(
        {
            "rank": rank,
            "ticker": setup.ticker,
            "symbol": symbol(setup.ticker),
            "kind": setup.kind,
            "label": SETUP_LABELS[setup.kind],
            "date": setup.date,
            "close": setup.close,
            "stop": setup.stop,
            "target": setup.target,
            "resistance": setup.resistance,
            "support": setup.support,
            "sma50": setup.sma50,
            "sma200": setup.sma200,
            "volume_ratio": setup.volume_ratio,
            "risk_pct": setup.risk_pct,
            "reward_pct": setup.reward_pct,
            "reward_to_risk": setup.reward_to_risk,
            "max_hold_days": setup.max_hold_days,
            "reason": setup.reason,
            "news": setup.news,
        }
    )


def scan_dict(scan: SwingScan, top_n: int) -> dict[str, Any]:
    setups = [setup_dict(s, rank) for rank, s in enumerate(scan.setups, start=1)]
    for item in setups:
        item["top"] = item["rank"] <= top_n
    counts = {kind: sum(s["kind"] == kind for s in setups) for kind in SETUP_LABELS}
    return {
        "date": scan.date,
        "market_up": scan.market_up,
        "stocks": scan.stocks,
        "setups": setups,
        "counts": counts,
    }


# --- live (delayed intraday) -----------------------------------------------------------------


def session_fraction(at: datetime) -> float:
    """How much of the NSE session has passed at ``at`` (IST), between 0 and 1."""
    at = at.astimezone(IST) if at.tzinfo else at
    start = datetime.combine(at.date(), MARKET_OPEN)
    minutes = (at.replace(tzinfo=None) - start).total_seconds() / 60
    return min(max(minutes / SESSION_MINUTES, 0.0), 1.0)


def market_open(now: datetime) -> bool:
    now = now.astimezone(IST)
    return now.weekday() < 5 and MARKET_OPEN <= now.time() <= MARKET_CLOSE


def summarise_intraday(frame: pd.DataFrame) -> dict[str, Any] | None:
    """Reduce one session of intraday bars (IST wall-clock index) to a quote."""
    frame = frame.dropna(subset=["Close"])
    if frame.empty:
        return None
    stamp = pd.Timestamp(frame.index[-1])
    return clean(
        {
            "session": stamp.strftime("%Y-%m-%d"),
            "time": stamp.strftime("%H:%M"),
            "price": float(frame["Close"].iloc[-1]),
            "open": float(frame["Open"].dropna().iloc[0]) if frame["Open"].notna().any() else None,
            "high": float(frame["High"].max()),
            "low": float(frame["Low"].min()),
            "volume": float(frame["Volume"].fillna(0).sum()),
            "minutes": (stamp - stamp.normalize()).total_seconds() / 60 + 5,
        }
    )


def volume_pace(quote: dict[str, Any], usual_volume: float | None) -> float | None:
    """Today's volume so far projected to a full session, as a multiple of the usual day."""
    if not usual_volume or not quote.get("volume"):
        return None
    elapsed = (quote["minutes"] - (MARKET_OPEN.hour * 60 + MARKET_OPEN.minute)) / SESSION_MINUTES
    elapsed = min(max(elapsed, 0.05), 1.0)
    return quote["volume"] / elapsed / usual_volume


def previous_close(close: float, close_date: str, quote: dict[str, Any]) -> float:
    """The close just before the quote's session, even if the daily data is a session behind."""
    if quote.get("prev_close") and (quote.get("prev_session") or "") > close_date:
        return quote["prev_close"]
    return close


def live_row(snap: dict[str, Any], quote: dict[str, Any] | None) -> dict[str, Any]:
    """The live price measured against the levels from the last close."""
    if not quote or quote["session"] <= snap["date"]:
        return {"live": False}
    price = quote["price"]
    prev = previous_close(snap["close"], snap["date"], quote)
    return clean(
        {
            "live": True,
            "price": price,
            "time": quote["time"],
            "session": quote["session"],
            "change": _pct(price, prev),
            "prev_close": prev,
            "day_open": quote.get("open"),
            "day_high": quote.get("high"),
            "day_low": quote.get("low"),
            "volume_pace": volume_pace(quote, snap.get("usual_volume")),
            "above_resistance": _pct(price, snap["next_resistance"]),
        }
    )


def breakouts_now(
    snapshots: dict[str, dict[str, Any]], quotes: dict[str, dict[str, Any]]
) -> dict[str, list[dict[str, Any]]]:
    """Stocks crossing, or close to, their resistance during today's (delayed) session.

    Mirrors the daily breakout rule (uptrend, first close above the previous 20-day high, heavy
    volume), but on the live price. Nothing is confirmed until the close.
    """
    crossing, approaching = [], []
    for ticker, snap in snapshots.items():
        live = live_row(snap, quotes.get(ticker))
        resistance = snap.get("next_resistance")
        if not live["live"] or not snap.get("uptrend") or not resistance:
            continue
        if live["prev_close"] > snap.get("resistance", resistance):
            continue  # broke out at the last close: today is not a fresh breakout
        row = {"ticker": ticker, "symbol": symbol(ticker), **snap, **live}
        pace = live.get("volume_pace") or 0
        if live["price"] > resistance:
            row["heavy_volume"] = pace >= BREAKOUT_VOLUME
            crossing.append(row)
        elif live["price"] >= resistance * (1 - APPROACH_PCT):
            approaching.append(row)
    crossing.sort(key=lambda r: (not r["heavy_volume"], -(r.get("volume_pace") or 0)))
    approaching.sort(key=lambda r: -(r["above_resistance"] or -1))
    return {"crossing": clean(crossing), "approaching": clean(approaching)}


def setup_progress(setup: dict[str, Any], quote: dict[str, Any] | None) -> dict[str, Any]:
    """Where a setup's live price sits between its stop-loss and target."""
    if not quote or quote["session"] <= setup["date"]:
        return {"live": False}
    price = quote["price"]
    status = "watching"
    if quote.get("low") is not None and quote["low"] <= setup["stop"]:
        status = "below_stop"
    elif quote.get("high") is not None and quote["high"] >= setup["target"]:
        status = "reached_target"
    elif setup.get("kind") != "breakout" and price > setup.get("resistance", float("inf")):
        status = "above_resistance"
    span = setup["target"] - setup["stop"]
    return clean(
        {
            "live": True,
            "price": price,
            "time": quote["time"],
            "change": _pct(price, previous_close(setup["close"], setup["date"], quote)),
            "position": (price - setup["stop"]) / span if span > 0 else None,
            "status": status,
        }
    )


# --- replay ----------------------------------------------------------------------------------


def replay_summary(trades: pd.DataFrame) -> list[dict[str, Any]]:
    """Per-setup and overall stats over finished replayed trades."""
    closed = trades[trades["outcome"] != "open"]
    rows = []
    groups = [(kind, closed[closed["setup"] == kind]) for kind in SETUP_LABELS]
    for kind, group in [*groups, ("all", closed)]:
        label = SETUP_LABELS.get(kind, "All setups")
        if group.empty:
            rows.append({"setup": kind, "label": label, "trades": 0})
            continue
        rows.append(
            {
                "setup": kind,
                "label": label,
                "trades": len(group),
                "hit_target": (group["outcome"] == "target").mean(),
                "hit_stop": (group["outcome"] == "stop").mean(),
                "time_up": (group["outcome"] == "time").mean(),
                "made_money": (group["return"] > 0).mean(),
                "avg_return": group["return"].mean(),
                "best": group["return"].max(),
                "worst": group["return"].min(),
                "avg_days": group["days_held"].mean(),
                "rupees": group["rupees"].sum(),
                "still_open": int(
                    ((trades["outcome"] == "open") & (trades["setup"] == kind)).sum()
                    if kind != "all"
                    else (trades["outcome"] == "open").sum()
                ),
            }
        )
    return clean(rows)


def replay_curve(trades: pd.DataFrame) -> list[dict[str, Any]]:
    """Running total of rupees from finished trades, by exit date."""
    closed = trades[trades["outcome"] != "open"]
    if closed.empty:
        return []
    daily = closed.groupby("exit_date")["rupees"].sum().sort_index().cumsum()
    return clean([{"time": day, "value": value} for day, value in daily.items()])


def trades_records(trades: pd.DataFrame) -> list[dict[str, Any]]:
    records = trades.assign(
        symbol=trades["ticker"].map(symbol),
        label=trades["setup"].map(SETUP_LABELS),
    ).to_dict("records")
    return clean(records)


def candles(frame: pd.DataFrame, days: int = 520) -> dict[str, list[dict[str, Any]]]:
    """Daily candles, volume and moving averages for the chart."""
    prices = frame.dropna(subset=["Open", "High", "Low", "Close"])
    close = prices["Close"]
    averages = {n: close.rolling(n).mean() for n in (20, 50, 200)}
    prices = prices.tail(days)
    times = prices.index.strftime("%Y-%m-%d")
    out: dict[str, list[dict[str, Any]]] = {
        "candles": [
            {"time": t, "open": o, "high": h, "low": lo, "close": c}
            for t, o, h, lo, c in zip(
                times, prices["Open"], prices["High"], prices["Low"], prices["Close"], strict=True
            )
        ],
        "volume": [
            {"time": t, "value": v, "up": c >= o}
            for t, v, c, o in zip(
                times, prices["Volume"].fillna(0), prices["Close"], prices["Open"], strict=True
            )
        ],
    }
    for n, series in averages.items():
        series = series.reindex(prices.index)
        out[f"sma{n}"] = [
            {"time": t, "value": v} for t, v in zip(times, series, strict=True) if pd.notna(v)
        ]
    return clean(out)
