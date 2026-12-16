"""Keeps the website's data fresh: daily closes, delayed intraday quotes and derived views.

Each background job opens its own SQLite cache because a connection cannot be shared across
threads. Pages read the latest immutable state objects, so they never wait for a refresh.
"""

from __future__ import annotations

import logging
import threading
import time as clock
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from tradingtips.config import load_screener_config
from tradingtips.data import BENCHMARK_TICKER, Cache, MarketData
from tradingtips.data.market import (
    DAILY_BAR_FINAL_AT,
    IST,
    daily_from_intraday,
    drop_unfinished_bar,
    fill_missing_sessions,
    split_download,
)
from tradingtips.data.universe import NIFTY50, NIFTY_MIDCAP150, to_yahoo
from tradingtips.pipeline import find_candidates, long_term_day, swing_tickers
from tradingtips.swing import (
    MIN_HISTORY,
    SwingBacktest,
    find_setups,
    run_swing_backtest,
    swing_settings,
)
from tradingtips.web.analysis import (
    candles,
    clean,
    market_open,
    market_summary,
    scan_dict,
    stock_snapshot,
    summarise_intraday,
    symbol,
)

log = logging.getLogger(__name__)

PRICE_PERIOD = "2y"
LIVE_INTERVAL = 90  # seconds between intraday refreshes while the market is open
REPLAY_MONTHS = (3, 6, 12)
SETUP_HEADLINES = 3
FUNDAMENTAL_KEYS = ("name", "sector", "industry", "pe", "market_cap", "debt_to_equity", "roe")


@dataclass
class DailyState:
    """Everything worked out from the latest daily closes."""

    date: str
    market: dict[str, Any]
    prices: dict[str, pd.DataFrame]
    benchmark: pd.DataFrame | None
    snapshots: dict[str, dict[str, Any]]
    scan: dict[str, Any]
    loaded_at: float = field(default_factory=clock.time)
    replays: dict[int, SwingBacktest] = field(default_factory=dict)


@dataclass
class LiveState:
    quotes: dict[str, dict[str, Any]]
    fetched_at: float = field(default_factory=clock.time)


def universe_of(ticker: str) -> str:
    name = symbol(ticker)
    return "nifty50" if name in NIFTY50 else "midcap150" if name in NIFTY_MIDCAP150 else ""


class Service:
    def __init__(self, cache_path: str | Path, config_path: str | Path | None = None) -> None:
        self.cache_path = str(cache_path)
        self.config = load_screener_config(config_path)
        self.settings = swing_settings(self.config) or swing_settings({"swing": {}})
        self.tickers = swing_tickers(self.settings)
        self.daily: DailyState | None = None
        self.live: LiveState | None = None
        self.fundamentals: dict[str, dict[str, Any]] = {}
        self.long_term: dict[str, Any] | None = None
        self.errors: dict[str, str] = {}
        self._lock = threading.Lock()
        self._jobs: dict[str, float] = {}
        self._stop = threading.Event()

    # --- data access ----------------------------------------------------------------------

    @contextmanager
    def market(self, period: str = PRICE_PERIOD) -> Iterator[MarketData]:
        cache = Cache(self.cache_path)
        try:
            yield MarketData(cache, period=period)
        finally:
            cache.close()

    def load(self, prices: dict[str, pd.DataFrame], benchmark: pd.DataFrame | None) -> DailyState:
        """Work out the daily state from price frames (used by the refresh job and by tests)."""
        snapshots = {}
        for ticker, frame in prices.items():
            snap = stock_snapshot(frame)
            if snap is not None:
                snap["universe"] = universe_of(ticker)
                snap["history"] = len(frame) >= MIN_HISTORY
                snapshots[ticker] = snap
        scan = find_setups(prices, benchmark, {**self.settings, "top_n": len(prices)})
        market = market_summary(benchmark)
        state = DailyState(
            date=market.get("date") or scan.date or "",
            market=market,
            prices=prices,
            benchmark=benchmark,
            snapshots=snapshots,
            scan=scan_dict(scan, int(self.settings["top_n"])),
        )
        self.daily = state
        return state

    def refresh_daily(self, refresh: bool = False) -> None:
        with self.market() as market:
            prices = market.get_prices([*self.tickers, BENCHMARK_TICKER], refresh=refresh)
            prices = self.fill_gaps(prices)
            benchmark = prices.pop(BENCHMARK_TICKER, None)
            if not prices:
                raise RuntimeError("No prices could be downloaded from Yahoo Finance.")
            if benchmark is None or benchmark.empty:
                raise RuntimeError("No Nifty 50 prices could be downloaded from Yahoo Finance.")
            state = self.load(prices, benchmark)
            for setup in state.scan["setups"]:
                if setup["top"] or setup["kind"] == "breakout":
                    setup["news"] = market.get_news(setup["ticker"], limit=SETUP_HEADLINES)
        log.info("Daily data loaded for %d stocks, latest close %s", len(prices), state.date)

    def fill_gaps(self, prices: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """Rebuild recent sessions missing from Yahoo's daily series out of its hourly bars."""
        try:
            rebuilt = self.recent_sessions(list(prices))
        except Exception:
            log.warning("Hourly prices unavailable; daily gaps left as they are", exc_info=True)
            return prices
        filled = {
            t: fill_missing_sessions(f, rebuilt.get(t, f.iloc[:0])) for t, f in prices.items()
        }
        added = sum(len(filled[t]) - len(prices[t]) for t in prices)
        if added:
            log.info("Rebuilt %d missing daily bars from hourly prices", added)
        return filled

    def recent_sessions(self, tickers: list[str]) -> dict[str, pd.DataFrame]:
        """The last few finished sessions per ticker, built from hourly bars."""
        import yfinance as yf

        raw = yf.download(
            tickers,
            period="5d",
            interval="60m",
            group_by="ticker",
            auto_adjust=True,
            progress=False,
            threads=True,
        )
        return {
            t: drop_unfinished_bar(daily_from_intraday(f))
            for t, f in split_download(raw, tickers).items()
        }

    def refresh_live(self) -> None:
        import yfinance as yf

        tickers = [*self.tickers, BENCHMARK_TICKER]
        raw = yf.download(
            tickers,
            period="5d",
            interval="5m",
            group_by="ticker",
            auto_adjust=False,
            progress=False,
            threads=True,
        )
        frames = split_download(raw, tickers)
        quotes = {}
        for ticker, frame in frames.items():
            day = frame.index.normalize()
            quote = summarise_intraday(frame[day == day[-1]])
            if not quote:
                continue
            earlier = frame[day < day[-1]]
            if not earlier.empty:
                quote["prev_session"] = earlier.index[-1].strftime("%Y-%m-%d")
                quote["prev_close"] = float(earlier["Close"].iloc[-1])
            quotes[ticker] = quote
        if not quotes:
            raise RuntimeError("No intraday quotes returned by Yahoo Finance.")
        self.live = LiveState(quotes)
        log.info("Live quotes for %d tickers", len(quotes))

    def refresh_fundamentals(self) -> None:
        with self.market() as market:
            for ticker in self.tickers:
                data = market.cache.load_document("fundamentals", ticker)
                if data:
                    self.fundamentals[ticker] = {k: data.get(k) for k in FUNDAMENTAL_KEYS}
            for ticker in self.tickers:
                if self._stop.is_set():
                    return
                data = market.get_fundamentals(ticker)
                if data:
                    self.fundamentals[ticker] = {k: data.get(k) for k in FUNDAMENTAL_KEYS}

    def refresh_long_term(self) -> None:
        with self.market() as market:
            candidates = find_candidates(market, self.config)
        self.long_term = clean(
            {
                "date": max((c.price_date for c in candidates if c.price_date), default=None),
                "screens": [s.get("name") for s in self.config.get("screeners", [])],
                "min_screens_passed": self.config.get("min_screens_passed", 1),
                "candidates": [
                    {
                        "ticker": c.ticker,
                        "symbol": symbol(c.ticker),
                        "price": c.price,
                        "price_date": c.price_date,
                        "page": c.ticker in self.tickers,
                        "screens": c.screens,
                        "reasons": c.reasons,
                        "news": c.news[:3],
                        "fundamentals": {
                            k: c.fundamentals.get(k) for k in (*FUNDAMENTAL_KEYS, "summary")
                        },
                    }
                    for c in candidates
                ],
            }
        )

    def company(self, ticker: str) -> dict[str, Any]:
        """Company figures for one stock, from memory or the cache (downloaded if missing)."""
        known = self.fundamentals.get(ticker)
        if known and known.get("name"):
            return known
        try:
            with self.market() as market:
                data = market.get_fundamentals(ticker)
        except Exception as exc:  # the page still works without company figures
            log.warning("Fundamentals failed for %s: %s", ticker, exc)
            return {}
        return {k: data.get(k) for k in FUNDAMENTAL_KEYS}

    # --- derived views ----------------------------------------------------------------------

    def replay(self, months: int) -> SwingBacktest | None:
        state = self.daily
        if state is None:
            return None
        if months not in state.replays:
            with self._lock:
                if months not in state.replays:
                    state.replays[months] = run_swing_backtest(
                        state.prices, state.benchmark, self.settings, months=months
                    )
        return state.replays[months]

    def quote(self, ticker: str) -> dict[str, Any] | None:
        return self.live.quotes.get(ticker) if self.live else None

    def stock_chart(self, ticker: str) -> dict[str, Any] | None:
        state = self.daily
        frame = state.prices.get(ticker) if state else None
        return candles(frame) if frame is not None else None

    def benchmark_chart(self, days: int = 520) -> list[dict[str, Any]]:
        """Nifty 50 closes for comparing a stock's chart with the market."""
        state = self.daily
        if state is None or state.benchmark is None:
            return []
        closes = state.benchmark["Close"].dropna().tail(days)
        return clean([{"time": t.strftime("%Y-%m-%d"), "value": v} for t, v in closes.items()])

    def news(self, ticker: str, limit: int = 6) -> list[str]:
        try:
            with self.market() as market:
                return market.get_news(ticker, limit=limit)
        except Exception as exc:  # the page still works without headlines
            log.warning("News failed for %s: %s", ticker, exc)
            return []

    def resolve(self, name: str) -> str | None:
        ticker = to_yahoo(name)
        state = self.daily
        if state and ticker in state.snapshots:
            return ticker
        return None

    # --- scheduling -------------------------------------------------------------------------

    def _run(self, name: str, job, *args) -> None:
        self._jobs[name] = clock.time()
        try:
            job(*args)
            self.errors.pop(name, None)
        except Exception as exc:
            log.exception("%s refresh failed", name)
            self.errors[name] = str(exc)

    def daily_due(self, now: datetime) -> bool:
        """A refresh is due with no data yet, or once a newer close should exist."""
        state = self.daily
        if state is None:
            return True
        last_try = self._jobs.get("daily", 0)
        if clock.time() - last_try < 15 * 60:
            return False
        today = now.date()
        if now.weekday() < 5 and now.time() >= DAILY_BAR_FINAL_AT:
            return state.date < today.isoformat()
        # Before today's close the latest finished session should be the previous weekday
        # (holidays aside, hence the slower retry).
        previous = today - timedelta(days={0: 3, 6: 2}.get(today.weekday(), 1))
        behind = state.date < previous.isoformat() and clock.time() - last_try >= 3600
        return behind or clock.time() - state.loaded_at > 6 * 3600

    def long_term_due(self, now: datetime) -> bool:
        """The long-term screen is a weekly list: rebuilt on the configured days only."""
        if clock.time() - self._jobs.get("long_term", 0) < 6 * 3600:
            return False
        if self.long_term is None:
            return True
        state = self.daily
        return bool(
            state
            and long_term_day(self.config, date.fromisoformat(state.date))
            and (self.long_term.get("date") or "") < state.date
        )

    def tick(self) -> None:
        now = datetime.now(IST)
        if self.daily_due(now):
            self._run("daily", self.refresh_daily, self.daily is not None)
        live_age = clock.time() - (self.live.fetched_at if self.live else 0)
        if (market_open(now) and live_age > LIVE_INTERVAL) or self.live is None:
            if clock.time() - self._jobs.get("live", 0) > LIVE_INTERVAL:
                self._run("live", self.refresh_live)
        if self.long_term_due(now):
            self._run("long_term", self.refresh_long_term)
        if clock.time() - self._jobs.get("fundamentals", 0) > 24 * 3600:
            self._jobs["fundamentals"] = clock.time()
            threading.Thread(
                target=self._run, args=("fundamentals", self.refresh_fundamentals), daemon=True
            ).start()

    def start(self) -> None:
        def loop() -> None:
            while not self._stop.is_set():
                self.tick()
                self._stop.wait(20)

        threading.Thread(target=loop, name="tradingtips-refresh", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
