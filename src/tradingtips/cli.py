"""Command-line interface: ``tradingtips run`` and ``tradingtips report``."""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
from pathlib import Path

from tradingtips.agent import LLMError, build_prompt, get_llm_client
from tradingtips.agent.digest import SYSTEM_PROMPT
from tradingtips.backtest import format_backtest, run_backtest
from tradingtips.config import Settings, load_dotenv, load_screener_config
from tradingtips.data import BENCHMARK_TICKER, Cache, MarketData, resolve_universe
from tradingtips.disclaimer import DISCLAIMER, with_disclaimer
from tradingtips.ledger import Ledger
from tradingtips.notify import NotifyError, get_notifiers
from tradingtips.pipeline import (
    find_candidates,
    find_swing_setups,
    long_term_day,
    market_today,
    run_daily,
    run_report,
    swing_tickers,
)
from tradingtips.swing import MIN_HISTORY as SWING_MIN_HISTORY
from tradingtips.swing import (
    format_swing_backtest,
    format_swing_section,
    run_swing_backtest,
    swing_settings,
)

log = logging.getLogger("tradingtips")

# The backtest loads five years of prices; dated revenue and debt go back about three.
MAX_BACKTEST_MONTHS = 36
BACKTEST_PRICE_PERIOD = "5y"

NO_LONG_TERM_BRIEF = (
    "NO LONG-TERM DIGEST TODAY: today's email has only the swing setups, which the program "
    "writes itself. Send it with 'tradingtips run --no-llm'."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tradingtips",
        description="AI stock research assistant for beginner NSE investors.",
        epilog=DISCLAIMER,
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="show debug logging")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="run the daily pipeline and send the digest")
    run.add_argument(
        "--dry-run",
        action="store_true",
        help="print the digest instead of sending it, and do not write to the ledger",
    )
    run.add_argument("--no-llm", action="store_true", help="use the offline template digest")
    run.add_argument(
        "--digest-file",
        help="send this already-written digest text instead of calling an LLM (see 'brief')",
    )
    run.add_argument("--config", help="path to the screener config JSON")
    run.add_argument("--refresh", action="store_true", help="ignore cached market data")

    brief = commands.add_parser(
        "brief", help="print the writing brief (rules + today's candidates) for an external writer"
    )
    brief.add_argument("--config", help="path to the screener config JSON")
    brief.add_argument("--refresh", action="store_true", help="ignore cached market data")

    report = commands.add_parser("report", help="paper-trading performance vs the Nifty 50")
    report.add_argument("--send", action="store_true", help="also send the report to your channels")
    report.add_argument("--refresh", action="store_true", help="ignore cached market data")

    backtest = commands.add_parser(
        "backtest", help="replay the screens over past months to see how the picks did"
    )
    backtest.add_argument(
        "--months",
        type=int,
        default=3,
        choices=range(1, MAX_BACKTEST_MONTHS + 1),
        metavar=f"1-{MAX_BACKTEST_MONTHS}",
        help="how far back to replay",
    )
    backtest.add_argument("--config", help="path to the screener config JSON")
    backtest.add_argument("--csv", help="also save every replayed pick to this CSV file")
    backtest.add_argument("--refresh", action="store_true", help="ignore cached market data")

    swing = commands.add_parser(
        "swing", help="print today's swing setups (trend, support, resistance, stop, target)"
    )
    swing.add_argument("--config", help="path to the screener config JSON")
    swing.add_argument("--refresh", action="store_true", help="ignore cached market data")

    swing_backtest = commands.add_parser(
        "swing-backtest", help="replay the swing setups trade by trade over past months"
    )
    swing_backtest.add_argument(
        "--months",
        type=int,
        default=6,
        choices=range(1, MAX_BACKTEST_MONTHS + 1),
        metavar=f"1-{MAX_BACKTEST_MONTHS}",
        help="how far back to replay",
    )
    swing_backtest.add_argument("--hold", type=int, help="most trading days to stay in a trade")
    swing_backtest.add_argument("--config", help="path to the screener config JSON")
    swing_backtest.add_argument("--csv", help="also save every replayed trade to this CSV file")
    swing_backtest.add_argument("--refresh", action="store_true", help="ignore cached data")

    serve = commands.add_parser("serve", help="run the website (needs the 'web' extra)")
    serve.add_argument("--host", default="127.0.0.1", help="address to listen on")
    serve.add_argument("--port", type=int, default=8000, help="port to listen on")
    serve.add_argument("--config", help="path to the screener config JSON")
    return parser


def _serve(settings: Settings, args: argparse.Namespace) -> None:
    try:
        import uvicorn

        from tradingtips.web.app import create_app
        from tradingtips.web.service import Service
    except ImportError as exc:
        raise RuntimeError(
            f"The website needs extra packages ({exc.name}): pip install -e '.[web]'"
        ) from exc
    service = Service(settings.cache_db, args.config or settings.config_path)
    password = os.environ.get("TRADINGTIPS_SITE_PASSWORD") or None
    app = create_app(service, password=password)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


class _WrittenDigest:
    """Stands in for an LLM when the digest text was written outside this program."""

    def __init__(self, path: str) -> None:
        file = Path(path)
        if not file.is_file() or not file.read_text(encoding="utf-8").strip():
            raise ValueError(f"Digest file is missing or empty: {path}")
        self._text = file.read_text(encoding="utf-8")

    def complete(self, system: str, user: str) -> str:
        # The text must cover the shortlist that is about to be recorded in the ledger.
        tickers = re.findall(r'"ticker": "([^".]+)', user)
        missing = [t for t in tickers if t not in self._text]
        if missing:
            raise ValueError(f"the digest file does not mention {', '.join(missing)}")
        return self._text


def _llm_for_run(settings: Settings, args: argparse.Namespace):
    if args.no_llm:
        return None
    if args.digest_file:
        return _WrittenDigest(args.digest_file)
    try:
        return get_llm_client(settings)
    except LLMError as exc:
        if not args.dry_run:
            raise
        log.warning("%s. Dry run: using the offline template digest instead.", exc)
        return None


def _backtest(market: MarketData, tickers: list[str], config: dict, args: argparse.Namespace):
    def load(refresh: bool):
        universe = market.load_universe(tickers, refresh=refresh)
        benchmark = market.get_prices([BENCHMARK_TICKER], refresh=refresh).get(BENCHMARK_TICKER)
        histories = {t: market.get_fundamental_history(t, refresh=refresh) for t in universe}
        return run_backtest(universe, benchmark, config, months=args.months, histories=histories)

    if args.refresh:
        return load(True)
    try:
        result = load(False)
        if result.short_stocks <= result.stocks / 2:
            return result
    except RuntimeError:
        pass
    # The cache may hold the shorter history the daily run downloads.
    log.info("Cached prices do not go back far enough; downloading a longer history.")
    return load(True)


def _short_histories(prices: dict, months: int) -> list[str]:
    """Tickers whose prices lack the run-up the swing replay needs before its start."""
    rows = months * 21 + SWING_MIN_HISTORY
    return [ticker for ticker, frame in prices.items() if len(frame) < rows]


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
        stream=sys.stderr,
    )
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)
    load_dotenv()
    settings = Settings.from_env()
    if args.command == "serve":
        try:
            _serve(settings, args)
        except RuntimeError as exc:
            log.error("%s", exc)
            return 1
        return 0
    cache = Cache(settings.cache_db)
    market = MarketData(cache)
    ledger = Ledger(settings.ledger_path)

    try:
        if args.command == "run":
            config = load_screener_config(
                args.config or settings.config_path, required=bool(args.config)
            )
            today = market_today()
            # Resolve the LLM and channels first so a misconfiguration fails before any work.
            # Swing-only days write no long-term digest, so they need no writer.
            llm = _llm_for_run(settings, args) if long_term_day(config, today) else None
            notifiers = [] if args.dry_run else get_notifiers(settings)
            result = run_daily(
                market,
                config,
                ledger,
                llm,
                notifiers,
                dry_run=args.dry_run,
                refresh=args.refresh,
                today=today,
            )
            if args.dry_run:
                print(result.digest)
                log.info("Dry run: nothing was sent and the ledger was not updated.")
            else:
                log.info("Digest delivered via: %s", ", ".join(result.delivered_to) or "nothing")
        elif args.command == "brief":
            config = load_screener_config(
                args.config or settings.config_path, required=bool(args.config)
            )
            today = market_today()
            if not long_term_day(config, today):
                print(NO_LONG_TERM_BRIEF)
            else:
                candidates = find_candidates(market, config, refresh=args.refresh)
                print(f"{SYSTEM_PROMPT}\n{build_prompt(candidates, today)}")
        elif args.command == "backtest":
            config = load_screener_config(
                args.config or settings.config_path, required=bool(args.config)
            )
            tickers = resolve_universe(config.get("universe", "nifty50"), config.get("tickers"))
            result = _backtest(MarketData(cache, BACKTEST_PRICE_PERIOD), tickers, config, args)
            if args.csv:
                result.picks.to_csv(args.csv, index=False)
            print(format_backtest(result))
        elif args.command in ("swing", "swing-backtest"):
            config = load_screener_config(
                args.config or settings.config_path, required=bool(args.config)
            )
            swing = swing_settings(config)
            if swing is None:
                raise ValueError("Swing setups are switched off: set 'swing' in the config.")
            if args.command == "swing":
                scan = find_swing_setups(market, config, refresh=args.refresh)
                print(with_disclaimer(format_swing_section(scan)))
            else:
                if args.hold:
                    swing = swing_settings({"swing": {**swing, "max_hold_days": args.hold}})
                history = MarketData(cache, BACKTEST_PRICE_PERIOD)
                tickers = [*swing_tickers(swing), BENCHMARK_TICKER]
                prices = history.get_prices(tickers, refresh=args.refresh)
                short = [] if args.refresh else _short_histories(prices, args.months)
                if short:
                    # The cache may hold the shorter history the daily run downloads.
                    log.info("Downloading a longer price history for %d stock(s).", len(short))
                    prices.update(history.get_prices(short, refresh=True))
                result = run_swing_backtest(
                    prices, prices.pop(BENCHMARK_TICKER, None), swing, months=args.months
                )
                if args.csv:
                    result.trades.to_csv(args.csv, index=False)
                print(format_swing_backtest(result))
        else:
            text = run_report(market, ledger, refresh=args.refresh)
            print(text)
            if args.send:
                for notifier in get_notifiers(settings):
                    notifier.send("TradingTips paper-trading report (not financial advice)", text)
    except (LLMError, NotifyError, RuntimeError, ValueError) as exc:
        log.error("%s", exc)
        return 1
    finally:
        cache.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
