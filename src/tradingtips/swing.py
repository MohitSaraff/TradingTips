"""Swing-trade setups: trend, support and resistance, with an entry, stop-loss and target.

These are chart patterns to study, not instructions. Nothing here places an order.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from tradingtips.disclaimer import with_disclaimer

SETUP_LABELS = {
    "breakout": "Breakout",
    "near_breakout": "Near breakout",
    "pullback": "Pullback",
}

DEFAULT_SWING_CONFIG: dict[str, Any] = {
    "enabled": True,
    "universes": ["nifty50", "midcap150"],
    "setups": list(SETUP_LABELS),
    "top_n": 5,
    "reward_to_risk": 3.0,
    "max_hold_days": 20,
    "min_risk_pct": 1.5,
    "max_risk_pct": 8.0,
    "cost_pct": 0.25,
}

MIN_HISTORY = 220  # the 200-day average plus the 20-day resistance window
MARKET_WINDOW = 50
STAKE = 10_000  # rupees per pretend trade in the replay


def swing_settings(config: dict[str, Any]) -> dict[str, Any] | None:
    """The swing section of the config with defaults filled in, or None when it is off."""
    section = config.get("swing")
    if not isinstance(section, dict) or not section.get("enabled", True):
        return None
    settings = {**DEFAULT_SWING_CONFIG, **section}
    unknown = [s for s in settings["setups"] if s not in SETUP_LABELS]
    if unknown:
        raise ValueError(
            f"Unknown swing setup {unknown[0]!r}. Available: {', '.join(SETUP_LABELS)}"
        )
    if float(settings["reward_to_risk"]) <= 0 or int(settings["max_hold_days"]) < 1:
        raise ValueError("Swing 'reward_to_risk' and 'max_hold_days' must be positive.")
    return settings


@dataclass
class SwingSetup:
    ticker: str
    kind: str
    date: str
    close: float
    stop: float
    target: float
    resistance: float
    support: float
    sma50: float
    sma200: float
    volume_ratio: float | None
    reward_to_risk: float
    max_hold_days: int
    news: list[str] = field(default_factory=list)

    @property
    def risk_pct(self) -> float:
        return (self.close - self.stop) / self.close

    @property
    def reward_pct(self) -> float:
        return (self.target - self.close) / self.close

    @property
    def reason(self) -> str:
        if self.kind == "breakout":
            volume = f" on {self.volume_ratio:.1f}x its usual volume" if self.volume_ratio else ""
            return f"closed above its resistance for the first time{volume}"
        if self.kind == "near_breakout":
            return "is trading in a tight range just below its resistance"
        return "dipped to its 20-day average and then closed above the previous day's high"


@dataclass
class SwingScan:
    """Today's setups. ``market_up`` is None when the Nifty 50 trend could not be worked out."""

    date: str | None
    market_up: bool | None
    setups: list[SwingSetup] = field(default_factory=list)
    stocks: int = 0


def _atr(prices: pd.DataFrame, window: int = 14) -> pd.Series:
    previous = prices["Close"].shift()
    true_range = pd.concat(
        [
            prices["High"] - prices["Low"],
            (prices["High"] - previous).abs(),
            (prices["Low"] - previous).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return true_range.rolling(window).mean()


def levels(prices: pd.DataFrame) -> pd.DataFrame:
    """Per-day trend, support, resistance and setup signals.

    Every value on a row uses only that day and earlier days, so a row can be read as what a
    trader knew at that day's close.
    """
    prices = prices.dropna(subset=["Open", "High", "Low", "Close"])
    close, high, low = prices["Close"], prices["High"], prices["Low"]
    sma20, sma50, sma200 = (close.rolling(n).mean() for n in (20, 50, 200))
    atr = _atr(prices)
    resistance = high.shift().rolling(20).max()  # highest high of the previous 20 days
    support = low.rolling(10).min()
    usual_volume = prices["Volume"].shift().rolling(20).mean()
    volume_ratio = prices["Volume"] / usual_volume.where(usual_volume > 0)
    uptrend = (close > sma50) & (sma50 > sma200)
    tight = (high.rolling(10).max() - support) / close < 0.06

    out = pd.DataFrame(
        {
            "open": prices["Open"],
            "high": high,
            "low": low,
            "close": close,
            "sma50": sma50,
            "sma200": sma200,
            "resistance": resistance,
            "support": support,
            "volume_ratio": volume_ratio,
            "breakout": uptrend
            & (close > resistance)
            & (close.shift() <= resistance.shift())
            & (volume_ratio > 1.5),
            "breakout_stop": np.maximum(support, close - 2 * atr),
            "near_breakout": uptrend & (close >= resistance * 0.98) & (close <= resistance) & tight,
            "near_breakout_stop": support - 0.25 * atr,
            "pullback": uptrend
            & (low.rolling(3).min() <= sma20 * 1.01)
            & (close > high.shift())
            & (close > sma20),
            "pullback_stop": low.rolling(5).min() - 0.25 * atr,
        }
    )
    return out


def market_uptrend(benchmark: pd.DataFrame | None) -> pd.Series:
    """True on days the index closed above its 50-day average."""
    if benchmark is None or benchmark.empty:
        return pd.Series(dtype=bool)
    closes = benchmark["Close"].dropna()
    return (closes > closes.rolling(MARKET_WINDOW).mean()).astype(bool)


def _risk_ok(entry: float, stop: float, settings: dict[str, Any]) -> bool:
    if not (np.isfinite(entry) and np.isfinite(stop)) or entry <= 0:
        return False
    risk = (entry - stop) / entry * 100
    return float(settings["min_risk_pct"]) <= risk <= float(settings["max_risk_pct"])


def find_setups(
    prices: dict[str, pd.DataFrame],
    benchmark: pd.DataFrame | None,
    settings: dict[str, Any],
) -> SwingScan:
    """Setups on the latest trading day, strongest first, at most one per stock."""
    market = market_uptrend(benchmark)
    last_days = [f["Close"].dropna().index[-1] for f in prices.values() if not f.empty]
    if not last_days:
        return SwingScan(None, None)
    today = max(last_days)
    scan = SwingScan(today.strftime("%Y-%m-%d"), None, stocks=len(prices))
    if today in market.index and market.index.get_loc(today) >= MARKET_WINDOW - 1:
        scan.market_up = bool(market.loc[today])
    if not scan.market_up:
        return scan

    reward = float(settings["reward_to_risk"])
    found: list[tuple[tuple, SwingSetup]] = []
    for ticker, frame in prices.items():
        table = levels(frame)
        if len(table) < MIN_HISTORY or table.index[-1] != today:
            continue
        row = table.iloc[-1]
        for order, kind in enumerate(settings["setups"]):
            stop = float(row[f"{kind}_stop"])
            close = float(row["close"])
            if not bool(row[kind]) or not _risk_ok(close, stop, settings):
                continue
            ratio = float(row["volume_ratio"]) if np.isfinite(row["volume_ratio"]) else None
            setup = SwingSetup(
                ticker=ticker,
                kind=kind,
                date=scan.date,
                close=close,
                stop=stop,
                target=close + reward * (close - stop),
                resistance=float(row["resistance"]),
                support=float(row["support"]),
                sma50=float(row["sma50"]),
                sma200=float(row["sma200"]),
                volume_ratio=ratio,
                reward_to_risk=reward,
                max_hold_days=int(settings["max_hold_days"]),
            )
            # Setups in config order; within one, heavier volume first, then the tighter stop.
            found.append(
                ((order, -(ratio or 0) if kind == "breakout" else 0, setup.risk_pct), setup)
            )
            break
    found.sort(key=lambda item: (item[0], item[1].ticker))
    scan.setups = [setup for _, setup in found][: max(int(settings["top_n"]), 0)]
    return scan


NEWS_NOTE = "Recent headlines (Yahoo Finance; check whether they explain the move):"


def format_swing_section(scan: SwingScan) -> str:
    """The plain-text swing section appended to the daily digest."""
    lines = ["SWING SETUPS TO STUDY (practice only, not buy or sell calls)"]
    if scan.market_up is None:
        lines.append("The Nifty 50 trend could not be worked out today, so no setups are shown.")
        return "\n".join(lines)
    if not scan.market_up:
        lines.append(
            "Market trend: the Nifty 50 closed below its 50-day average. No setups are shown "
            "while the market is weak, because breakouts fail more often then. Waiting is a "
            "valid decision for a swing trader."
        )
        return "\n".join(lines)
    lines.append(
        f"Market trend: the Nifty 50 closed above its 50-day average. {scan.stocks} stocks "
        f"were checked on {scan.date}."
    )
    if not scan.setups:
        lines.append("No stock formed a setup today. Most days produce few or none.")
        return "\n".join(lines)

    for rank, s in enumerate(scan.setups, start=1):
        lines += [
            "",
            f"{rank}. {s.ticker.removesuffix('.NS')} - {SETUP_LABELS[s.kind]}",
            f"- Trend: up. Close ₹{s.close:,.2f} is above the 50-day average ₹{s.sma50:,.2f}, "
            f"which is above the 200-day average ₹{s.sma200:,.2f}.",
            f"- Resistance ₹{s.resistance:,.2f} (highest price of the previous 20 days). "
            f"Support ₹{s.support:,.2f} (lowest price of the last 10 days).",
            f"- What happened: the stock {s.reason}.",
            f"- A trader's plan would be: entry near ₹{s.close:,.2f}, stop-loss ₹{s.stop:,.2f} "
            f"(risk {s.risk_pct:.1%}), target ₹{s.target:,.2f} (reward {s.reward_pct:.1%}, "
            f"{s.reward_to_risk:g} times the risk), and exit after {s.max_hold_days} trading "
            "days if neither is reached.",
        ]
        if s.news:
            lines.append(f"- {NEWS_NOTE}")
            lines += [f"    - {headline}" for headline in s.news]
    lines += [
        "",
        "How to use this: the levels are worked out from the last close. If the stock opens "
        "far from it the next day, the stop-loss stays where it is and the target moves so the "
        "reward is still the same multiple of the risk. The stop-loss is the part that "
        "protects you; a trade without one is not this setup.",
        "Reality check: in our own replay of 2022 to 2026, about 1 setup in 8 reached its "
        "target and almost half hit the stop-loss. The setups made money in rising markets "
        "and lost in flat ones. Run 'tradingtips swing-backtest' to see every past trade.",
    ]
    return "\n".join(lines)


# --- replay ---------------------------------------------------------------------------------


def simulate_trade(
    table: pd.DataFrame, signal: int, stop: float, settings: dict[str, Any]
) -> dict[str, Any] | None:
    """Buy at the open after ``signal`` and follow the trade day by day.

    If both the stop-loss and the target fall inside one day's range, the stop-loss is assumed
    to have been hit first.
    """
    first = signal + 1
    if first >= len(table):
        return None
    entry = float(table["open"].iloc[first])
    if not _risk_ok(entry, stop, settings):
        return None
    hold = int(settings["max_hold_days"])
    target = entry + float(settings["reward_to_risk"]) * (entry - stop)
    last = min(signal + hold, len(table) - 1)
    exit_price, outcome, day = float(table["close"].iloc[last]), "time", last
    if last < signal + hold:
        outcome = "open"
    for i in range(first, last + 1):
        day_open, high, low = (float(table[c].iloc[i]) for c in ("open", "high", "low"))
        if i > first and day_open <= stop:
            exit_price, outcome, day = day_open, "stop", i
        elif low <= stop:
            exit_price, outcome, day = stop, "stop", i
        elif high >= target:
            exit_price, outcome, day = max(target, day_open) if i > first else target, "target", i
        else:
            continue
        break
    return {
        "entry_date": table.index[first].strftime("%Y-%m-%d"),
        "entry": entry,
        "stop": stop,
        "target": target,
        "exit_date": table.index[day].strftime("%Y-%m-%d"),
        "exit": exit_price,
        "outcome": outcome,
        "days_held": day - first + 1,
        "last_row": day,
    }


TRADE_COLUMNS = [
    "ticker", "setup", "signal_date", "entry_date", "entry", "stop", "target", "exit_date",
    "exit", "outcome", "days_held", "return", "rupees",
]  # fmt: skip


@dataclass
class SwingBacktest:
    trades: pd.DataFrame
    start: str | None
    end: str | None
    stocks: int
    settings: dict[str, Any]

    @property
    def closed(self) -> pd.DataFrame:
        return self.trades[self.trades["outcome"] != "open"]


def run_swing_backtest(
    prices: dict[str, pd.DataFrame],
    benchmark: pd.DataFrame | None,
    settings: dict[str, Any],
    months: int = 6,
) -> SwingBacktest:
    """Replay every setup of the last ``months`` months as one pretend trade each.

    A stock has at most one trade open per setup at a time. Returns are after ``cost_pct``.
    """
    market = market_uptrend(benchmark)
    if market.empty:
        raise RuntimeError("No Nifty 50 prices, so the market trend cannot be replayed.")
    end = market.index[-1]
    start = end - pd.DateOffset(months=months)
    cost = float(settings["cost_pct"]) / 100
    rows = []
    stocks = 0
    for ticker, frame in prices.items():
        table = levels(frame)
        if len(table) < MIN_HISTORY:
            continue
        stocks += 1
        market_up = market.reindex(table.index, method="ffill").eq(True)
        for kind in settings["setups"]:
            busy_until = -1
            for i in np.flatnonzero((table[kind] & market_up & (table.index > start)).to_numpy()):
                # A setup on the day the last trade ended is bought the next morning: no overlap.
                # Like the daily scan, skip days without enough history or with a stop-loss
                # outside the risk limits at the close.
                stop = float(table[f"{kind}_stop"].iloc[i])
                if i < max(busy_until, MIN_HISTORY - 1) or not _risk_ok(
                    float(table["close"].iloc[i]), stop, settings
                ):
                    continue
                trade = simulate_trade(table, int(i), stop, settings)
                if trade is None:
                    continue
                busy_until = trade.pop("last_row")
                gain = trade["exit"] / trade["entry"] - 1 - cost
                rows.append(
                    {
                        "ticker": ticker,
                        "setup": kind,
                        "signal_date": table.index[i].strftime("%Y-%m-%d"),
                        **trade,
                        "return": gain,
                        "rupees": gain * STAKE,
                    }
                )
    trades = pd.DataFrame(rows, columns=TRADE_COLUMNS)
    trades = trades.sort_values(["signal_date", "ticker", "setup"], ignore_index=True)
    return SwingBacktest(
        trades, start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"), stocks, settings
    )


def format_swing_backtest(result: SwingBacktest, show: int = 30) -> str:
    """Render the replay as plain text, wrapped in the disclaimer."""
    s = result.settings
    closed = result.closed
    lines = [
        "🔁 TradingTips swing-setup replay",
        f"{result.stocks} stocks, setups from {result.start} to {result.end}. Each trade: buy "
        f"at the next day's open, stop-loss below support, target {float(s['reward_to_risk']):g} "
        f"times the risk, exit after {s['max_hold_days']} trading days. ₹{STAKE:,} per trade, "
        f"{float(s['cost_pct']):g}% costs.",
        "",
    ]
    if closed.empty:
        lines.append("No finished trade in this period.")
        return with_disclaimer("\n".join(lines))

    lines.append(
        f"{'Setup':<15}{'Trades':>7}{'Hit target':>12}{'Hit stop':>10}{'Made money':>12}"
        f"{'Avg/trade':>11}{'Total ₹':>10}"
    )
    groups = [(SETUP_LABELS[k], closed[closed["setup"] == k]) for k in s["setups"]]
    for label, group in [*groups, ("All", closed)]:
        if group.empty:
            lines.append(f"{label:<15}{0:>7}")
            continue
        lines.append(
            f"{label:<15}{len(group):>7}{(group['outcome'] == 'target').mean():>12.0%}"
            f"{(group['outcome'] == 'stop').mean():>10.0%}{(group['return'] > 0).mean():>12.0%}"
            f"{group['return'].mean():>+11.2%}{group['rupees'].sum():>+10,.0f}"
        )

    recent = closed.sort_values("exit_date").tail(show)
    lines += ["", f"Last {len(recent)} finished trades (use --csv for all of them):"]
    lines.append(
        f"{'Stock':<13}{'Setup':<15}{'Bought':<12}{'Entry':>10}{'Stop':>10}{'Target':>10}"
        f"{'Sold':>12}{'Exit':>10}{'Result':>8}{'Days':>5}{'P/L ₹':>8}"
    )
    for t in recent.itertuples(index=False):
        lines.append(
            f"{t.ticker.removesuffix('.NS'):<13}{SETUP_LABELS[t.setup]:<15}{t.entry_date:<12}"
            f"{t.entry:>10,.2f}{t.stop:>10,.2f}{t.target:>10,.2f}{t.exit_date:>12}"
            f"{t.exit:>10,.2f}{t.outcome:>8}{t.days_held:>5}{t.rupees:>+8,.0f}"
        )
    still_open = len(result.trades) - len(closed)
    lines += [
        "",
        "How to read this: 'Result' is how the trade ended: target reached, stop-loss hit, or "
        "time ran out. 'Total ₹' adds up every trade as if each had its own "
        f"₹{STAKE:,}; many trades overlap, so it is not what one account would have earned."
        + (f" {still_open} trade(s) are still open and not counted." if still_open else ""),
        "",
        "Limits: the replay takes every setup, while the daily digest shows at most a few. "
        "The stocks are today's index lists, which leaves out companies that dropped "
        "out, so past results look better than they were. Real fills differ from the open "
        "price, and taxes are ignored. With a target of 3 times the risk, about 1 trade in 4 "
        "must reach it to break even if the others hit their stop-loss.",
    ]
    return with_disclaimer("\n".join(lines))
