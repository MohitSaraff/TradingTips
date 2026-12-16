"""Fetch NSE prices, fundamentals and news from Yahoo Finance, backed by the local cache."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from typing import Any

import pandas as pd

from tradingtips.data.cache import PRICE_COLUMNS, Cache
from tradingtips.data.history import build_history

log = logging.getLogger(__name__)

BENCHMARK_TICKER = "^NSEI"  # Nifty 50 index

PRICE_TTL = 6 * 3600
FUNDAMENTALS_TTL = 24 * 3600
NEWS_TTL = 3 * 3600
EARNINGS_HISTORY_ROWS = 40  # about ten years of quarterly results

IST = timezone(timedelta(hours=5, minutes=30))
# NSE closes at 15:30 IST; before this time today's daily bar is still an intraday quote.
DAILY_BAR_FINAL_AT = time(15, 45)

# yfinance ``info`` key -> our field name
FUNDAMENTAL_FIELDS = {
    "longName": "name",
    "sector": "sector",
    "industry": "industry",
    "longBusinessSummary": "summary",
    "trailingPE": "pe",
    "returnOnEquity": "roe",
    "marketCap": "market_cap",
    "totalDebt": "total_debt",
    "debtToEquity": "debt_to_equity",
    "revenueGrowth": "revenue_growth",
    "earningsGrowth": "earnings_growth",
    "dividendYield": "dividend_yield",
}


@dataclass
class StockData:
    """Everything the screeners know about one stock."""

    ticker: str
    prices: pd.DataFrame
    fundamentals: dict[str, Any] = field(default_factory=dict)

    @property
    def last_close(self) -> float | None:
        closes = self.prices["Close"].dropna() if not self.prices.empty else pd.Series(dtype=float)
        return float(closes.iloc[-1]) if not closes.empty else None

    @property
    def last_date(self) -> str | None:
        closes = self.prices["Close"].dropna() if not self.prices.empty else pd.Series(dtype=float)
        return closes.index[-1].strftime("%Y-%m-%d") if not closes.empty else None


class MarketData:
    """Cached access to Yahoo Finance data. Tickers are Yahoo symbols such as ``INFY.NS``."""

    def __init__(self, cache: Cache, period: str = "2y") -> None:
        self.cache = cache
        self.period = period

    # --- prices ---------------------------------------------------------------------------

    def get_prices(self, tickers: list[str], refresh: bool = False) -> dict[str, pd.DataFrame]:
        """Return daily OHLCV (split/dividend adjusted) per ticker. Failed tickers are omitted."""
        result: dict[str, pd.DataFrame] = {}
        missing: list[str] = []
        max_age = price_cache_max_age()
        for ticker in tickers:
            cached = None if refresh else self.cache.load_prices(ticker, max_age)
            if cached is None:
                missing.append(ticker)
            else:
                result[ticker] = cached

        if missing:
            fetched = self._download(missing)
            # Yahoo occasionally drops tickers from a batch request; retry those one at a time.
            for ticker in [t for t in missing if t not in fetched]:
                fetched.update(self._download([ticker]))
            for ticker in missing:
                frame = fetched.get(ticker)
                if frame is None:
                    # A stale cache is better than nothing if Yahoo is unavailable.
                    frame = self.cache.load_prices(ticker)
                    if frame is None:
                        log.warning("No price data for %s; skipping", ticker)
                        continue
                    log.warning("Using stale cached prices for %s", ticker)
                else:
                    self.cache.save_prices(ticker, frame)
                result[ticker] = frame
        return result

    def _download(self, tickers: list[str]) -> dict[str, pd.DataFrame]:
        import yfinance as yf

        try:
            raw = yf.download(
                tickers,
                period=self.period,
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                progress=False,
                threads=len(tickers) > 1,
            )
        except Exception as exc:  # network errors, Yahoo rate limits
            log.warning("Price download failed for %s: %s", tickers, exc)
            return {}
        return {t: drop_unfinished_bar(f) for t, f in split_download(raw, tickers).items()}

    # --- fundamentals ---------------------------------------------------------------------

    def get_fundamentals(self, ticker: str, refresh: bool = False) -> dict[str, Any]:
        """Return fundamentals for a ticker (empty dict if Yahoo has nothing)."""
        cached = (
            None if refresh else self.cache.load_document("fundamentals", ticker, FUNDAMENTALS_TTL)
        )
        if cached is not None:
            return cached
        import yfinance as yf

        try:
            info = yf.Ticker(ticker).info or {}
        except Exception as exc:
            log.warning("Fundamentals fetch failed for %s: %s", ticker, exc)
            return self.cache.load_document("fundamentals", ticker) or {}
        fundamentals = normalise_fundamentals(info)
        if fundamentals:
            self.cache.save_document("fundamentals", ticker, fundamentals)
        return fundamentals

    def get_fundamental_history(self, ticker: str, refresh: bool = False) -> dict[str, list]:
        """Return dated past fundamentals (see ``data.history``); empty if Yahoo has none."""
        kind = "fundamental_history"
        cached = None if refresh else self.cache.load_document(kind, ticker, FUNDAMENTALS_TTL)
        if cached is not None:
            return cached
        import yfinance as yf

        try:
            source = yf.Ticker(ticker)
            try:
                earnings = source.get_earnings_dates(limit=EARNINGS_HISTORY_ROWS)
            except Exception:  # yfinance raises when a company has no earnings history
                earnings = None
            history = build_history(
                earnings,
                source.income_stmt,
                source.quarterly_income_stmt,
                source.balance_sheet,
                source.quarterly_balance_sheet,
            )
        except Exception as exc:
            log.warning("Fundamental history fetch failed for %s: %s", ticker, exc)
            return self.cache.load_document(kind, ticker) or {}
        if any(history.values()):
            self.cache.save_document(kind, ticker, history)
        return history

    # --- news -----------------------------------------------------------------------------

    def get_news(self, ticker: str, limit: int = 5, refresh: bool = False) -> list[str]:
        """Return recent news headlines for a ticker (best effort; may be empty)."""
        cached = None if refresh else self.cache.load_document("news", ticker, NEWS_TTL)
        if cached is None:
            import yfinance as yf

            try:
                cached = parse_headlines(yf.Ticker(ticker).news or [])
            except Exception as exc:
                log.warning("News fetch failed for %s: %s", ticker, exc)
                return []
            self.cache.save_document("news", ticker, cached)
        return cached[:limit]

    # --- combined -------------------------------------------------------------------------

    def load_universe(self, tickers: list[str], refresh: bool = False) -> dict[str, StockData]:
        prices = self.get_prices(tickers, refresh=refresh)
        return {
            ticker: StockData(ticker, frame, self.get_fundamentals(ticker, refresh=refresh))
            for ticker, frame in prices.items()
        }


def split_download(raw: pd.DataFrame, tickers: list[str]) -> dict[str, pd.DataFrame]:
    """Split a ``yf.download(group_by="ticker")`` frame into one clean OHLCV frame per ticker."""
    frames: dict[str, pd.DataFrame] = {}
    if raw is None or raw.empty:
        return frames
    for ticker in tickers:
        if isinstance(raw.columns, pd.MultiIndex):
            if ticker not in raw.columns.get_level_values(0):
                continue
            frame = raw[ticker]
        else:
            frame = raw
        if not set(PRICE_COLUMNS).issubset(frame.columns):
            continue
        frame = frame[PRICE_COLUMNS].dropna(subset=["Close"])
        if frame.empty:
            continue
        frame = frame.copy()
        index = pd.to_datetime(frame.index)
        if index.tz is not None:
            index = index.tz_convert(IST)
        frame.index = index.tz_localize(None)
        frames[ticker] = frame
    return frames


def price_cache_max_age(now: datetime | None = None) -> float:
    """Cache lifetime for prices; anything fetched before today's bar was final expires then."""
    now = (now or datetime.now(IST)).astimezone(IST)
    final_at = datetime.combine(now.date(), DAILY_BAR_FINAL_AT, IST)
    if now < final_at:
        return PRICE_TTL
    return min(PRICE_TTL, (now - final_at).total_seconds())


def drop_unfinished_bar(frame: pd.DataFrame, now: datetime | None = None) -> pd.DataFrame:
    """Drop today's bar while the market may still be open, so only real closes are used."""
    now = (now or datetime.now(IST)).astimezone(IST)
    if now.time() >= DAILY_BAR_FINAL_AT:
        return frame
    return frame[frame.index < pd.Timestamp(now.date())]


def daily_from_intraday(frame: pd.DataFrame) -> pd.DataFrame:
    """Daily OHLCV built only from sessions with a final intraday bar."""
    frame = frame.dropna(subset=["Close"])
    complete = frame.groupby(frame.index.normalize()).filter(
        lambda day: day.index[-1].time() >= time(15, 15)
    )
    days = complete.groupby(complete.index.normalize())
    return pd.DataFrame(
        {
            "Open": days["Open"].first(),
            "High": days["High"].max(),
            "Low": days["Low"].min(),
            "Close": days["Close"].last(),
            "Volume": days["Volume"].sum(),
        },
        columns=PRICE_COLUMNS,
    )


def fill_missing_sessions(daily: pd.DataFrame, rebuilt: pd.DataFrame) -> pd.DataFrame:
    """Add sessions missing (or left blank) in Yahoo's daily series, using rebuilt bars."""
    if daily.empty or rebuilt.empty:
        return daily
    extra = rebuilt[(rebuilt.index > daily.index[0]) & ~rebuilt.index.isin(daily.index)]
    if extra.empty:
        return daily
    return pd.concat([daily, extra[daily.columns]]).sort_index()


def normalise_fundamentals(info: dict[str, Any]) -> dict[str, Any]:
    """Pick the fields we use out of a yfinance ``info`` dict, dropping missing values."""
    out: dict[str, Any] = {}
    for source, target in FUNDAMENTAL_FIELDS.items():
        value = info.get(source)
        if value is None or (isinstance(value, float) and pd.isna(value)):
            continue
        out[target] = value
    return out


def parse_headlines(items: list[dict[str, Any]]) -> list[str]:
    """Extract titles from yfinance news items (handles both old and new payload shapes)."""
    headlines = []
    for item in items:
        content = item.get("content") if isinstance(item.get("content"), dict) else item
        title = (content.get("title") or "").strip()
        if title and title not in headlines:
            headlines.append(title)
    return headlines
