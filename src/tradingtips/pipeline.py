"""The daily pipeline: fetch data -> screen -> digest -> ledger -> notify."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

import pandas as pd

from tradingtips.agent import LLMClient, build_digest, digest_title, write_digest_body
from tradingtips.data import BENCHMARK_TICKER, MarketData, resolve_universe
from tradingtips.ledger import Ledger, Suggestion, build_report, format_report
from tradingtips.notify import Notifier, RichMessage
from tradingtips.notify.html import build_rich_digest
from tradingtips.screeners import Candidate, build_screeners, run_screens
from tradingtips.swing import SwingScan, find_setups, format_swing_section, swing_settings

log = logging.getLogger(__name__)

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
SWING_HEADLINES = 3
IST = timezone(timedelta(hours=5, minutes=30))


def market_today() -> date:
    """Today's date in India, where NSE trades, whatever the host's time zone."""
    return datetime.now(IST).date()


@dataclass
class PipelineResult:
    candidates: list[Candidate]
    digest: str
    recorded: list[Suggestion]
    delivered_to: list[str]
    swing: SwingScan | None = None


def find_candidates(
    market: MarketData, config: dict[str, Any], refresh: bool = False
) -> list[Candidate]:
    tickers = resolve_universe(config.get("universe", "nifty50"), config.get("tickers"))
    universe = market.load_universe(tickers, refresh=refresh)
    if not universe:
        raise RuntimeError("No market data could be fetched; check your internet connection.")
    log.info("Loaded data for %d of %d tickers", len(universe), len(tickers))
    candidates = run_screens(
        universe,
        build_screeners(config.get("screeners", [])),
        min_screens_passed=int(config.get("min_screens_passed", 1)),
        top_n=config.get("top_n"),
    )
    for candidate in candidates:
        candidate.news = market.get_news(candidate.ticker, refresh=refresh)
    return candidates


def long_term_day(config: dict[str, Any], today: date) -> bool:
    """Whether today's digest includes the long-term ideas (``long_term_days`` in the config)."""
    days = {str(day).strip().lower() for day in config.get("long_term_days", ["Friday"])}
    unknown = sorted(days - set(WEEKDAYS))
    if unknown:
        raise ValueError(f"Unknown day {unknown[0]!r} in 'long_term_days'; use names like Friday.")
    return WEEKDAYS[today.weekday()] in days


def swing_tickers(settings: dict[str, Any]) -> list[str]:
    tickers: list[str] = []
    for name in settings["universes"]:
        tickers += resolve_universe(name)
    return list(dict.fromkeys(tickers))


def find_swing_setups(
    market: MarketData, config: dict[str, Any], refresh: bool = False
) -> SwingScan | None:
    """Today's swing setups, or None when the swing section is switched off in the config."""
    settings = swing_settings(config)
    if settings is None:
        return None
    prices = market.get_prices([*swing_tickers(settings), BENCHMARK_TICKER], refresh=refresh)
    benchmark = prices.pop(BENCHMARK_TICKER, None)
    scan = find_setups(prices, benchmark, settings)
    for setup in scan.setups:
        setup.news = market.get_news(setup.ticker, limit=SWING_HEADLINES, refresh=refresh)
    return scan


def _close_on(frame: pd.DataFrame | None, day: str | None) -> float | None:
    """The close on exactly ``day``, so a stock and the benchmark always start on the same date."""
    if frame is None or frame.empty or day is None:
        return None
    closes = frame["Close"].dropna()
    closes = closes[closes.index == pd.Timestamp(day)]
    return float(closes.iloc[-1]) if not closes.empty else None


def to_suggestions(candidates: list[Candidate], benchmark: pd.DataFrame | None) -> list[Suggestion]:
    suggestions = []
    for candidate in candidates:
        benchmark_entry = _close_on(benchmark, candidate.price_date)
        if candidate.price is None or candidate.price_date is None or benchmark_entry is None:
            log.warning(
                "Cannot record %s in the ledger: no stock and Nifty 50 close for the same day",
                candidate.ticker,
            )
            continue
        suggestions.append(
            Suggestion(
                date=candidate.price_date,
                ticker=candidate.ticker,
                entry_price=round(candidate.price, 4),
                benchmark_entry=round(benchmark_entry, 4),
                screens=";".join(candidate.screens),
                reasons=" | ".join(candidate.reasons),
            )
        )
    return suggestions


def rich_digest(
    market: MarketData,
    candidates: list[Candidate],
    swing: SwingScan | None,
    body: str,
    today: date,
    long_term: bool = True,
) -> RichMessage | None:
    """The formatted digest with a chart per swing setup, or None if it cannot be built.

    The plain-text digest is always sent, so a failure here must not stop the delivery.
    """
    try:
        charts: dict[str, bytes] = {}
        setups = swing.setups if swing else []
        if setups:
            from tradingtips.charts import swing_chart

            prices = market.get_prices([setup.ticker for setup in setups])
            for setup in setups:
                if setup.ticker in prices:
                    charts[setup.ticker] = swing_chart(prices[setup.ticker], setup)
        tickers = [candidate.ticker for candidate in candidates]
        return build_rich_digest(digest_title(today, long_term), body, tickers, swing, charts)
    except Exception as exc:
        log.error("Could not build the formatted digest (%s); sending plain text only", exc)
        return None


def run_daily(
    market: MarketData,
    config: dict[str, Any],
    ledger: Ledger,
    llm: LLMClient | None,
    notifiers: list[Notifier],
    dry_run: bool = False,
    refresh: bool = False,
    today: date | None = None,
) -> PipelineResult:
    """Run the whole pipeline. With ``dry_run`` nothing is sent and the ledger is not touched.

    Swing setups go out every run; the long-term ideas, and their ledger entries, only on the
    ``long_term_days`` in the config.
    """
    today = today or market_today()
    long_term = long_term_day(config, today)
    candidates = find_candidates(market, config, refresh=refresh) if long_term else []
    if long_term:
        log.info("%d candidate(s) passed the screens", len(candidates))
    else:
        log.info("Not a long-term day: sending the swing setups only")
    swing = find_swing_setups(market, config, refresh=refresh)
    body = write_digest_body(candidates, llm, today) if long_term else ""
    digest = build_digest(
        candidates,
        today=today,
        swing_section=format_swing_section(swing) if swing else "",
        body=body,
        long_term=long_term,
    )

    recorded: list[Suggestion] = []
    delivered: list[str] = []
    if dry_run:
        return PipelineResult(candidates, digest, recorded, delivered, swing)
    if not long_term and swing is None:
        log.info("Swing setups are switched off and today has no long-term ideas: nothing sent")
        return PipelineResult(candidates, digest, recorded, delivered, swing)

    if candidates:
        benchmark = market.get_prices([BENCHMARK_TICKER], refresh=refresh).get(BENCHMARK_TICKER)
        recorded = ledger.record(
            to_suggestions(candidates, benchmark),
            cooldown_days=int(config.get("ledger_cooldown_days", 30)),
        )
        log.info("Recorded %d new suggestion(s) in %s", len(recorded), ledger.path)

    kind = "digest" if long_term else "swing setups"
    subject = f"TradingTips {kind} - {today:%d %b %Y} (not financial advice)"
    rich = rich_digest(market, candidates, swing, body, today, long_term) if notifiers else None
    for notifier in notifiers:
        notifier.send(subject, digest, rich)
        delivered.append(notifier.name)
    return PipelineResult(candidates, digest, recorded, delivered, swing)


def run_report(market: MarketData, ledger: Ledger, refresh: bool = False) -> str:
    suggestions = ledger.read()
    tickers = list(dict.fromkeys(s.ticker for s in suggestions))
    prices = market.get_prices([*tickers, BENCHMARK_TICKER], refresh=refresh) if tickers else {}
    return format_report(build_report(suggestions, prices, prices.get(BENCHMARK_TICKER)))
