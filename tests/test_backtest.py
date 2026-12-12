from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from tests.conftest import make_prices, make_stock
from tradingtips import cli
from tradingtips.backtest import format_backtest, run_backtest
from tradingtips.data import BENCHMARK_TICKER, Cache, MarketData
from tradingtips.disclaimer import DISCLAIMER

CONFIG = {
    "min_screens_passed": 2,
    "top_n": 5,
    "screeners": [{"name": "above_sma"}, {"name": "positive_revenue_growth"}],
}


@pytest.fixture
def uptrend():
    """Like the shared fixture, with enough history before the replayed months."""
    return np.linspace(100, 200, 600)


@pytest.fixture
def crash():
    return np.concatenate([np.full(580, 100.0), np.linspace(99, 70, 20)])


@pytest.fixture
def universe(uptrend, crash):
    return {
        "GOOD": make_stock("GOOD", uptrend, revenue_growth=0.2),
        "BAD": make_stock("BAD", crash, revenue_growth=-0.2),
    }


@pytest.fixture
def benchmark(uptrend):
    return make_prices(uptrend * 100)


def test_picks_respect_cooldown_and_only_passing_stocks(universe, benchmark):
    result = run_backtest(universe, benchmark, CONFIG, months=2)

    assert set(result.picks["ticker"]) == {"GOOD"}
    dates = pd.to_datetime(result.picks["date"])
    assert len(dates) == 3
    assert (dates.diff().dropna() >= pd.Timedelta(days=30)).all()
    assert result.start == result.picks["date"].iloc[0]
    assert result.end == "2025-01-31"


def test_returns_are_measured_in_trading_days_against_nifty_and_average(universe, benchmark):
    result = run_backtest(universe, benchmark, CONFIG, months=2, horizons=(5,))
    pick = result.picks.iloc[0]
    day = pd.Timestamp(pick["date"])

    def change(stock):
        closes = stock.prices["Close"]
        start = closes.index.get_loc(day)
        return closes.iloc[start + 5] / closes.iloc[start] - 1

    good, bad = change(universe["GOOD"]), change(universe["BAD"])
    assert pick["entry_price"] == pytest.approx(universe["GOOD"].prices["Close"].loc[day])
    assert pick["return_5d"] == pytest.approx(good)
    assert pick["nifty_5d"] == pytest.approx(good)  # benchmark is the same series, scaled
    assert pick["average_stock_5d"] == pytest.approx((good + bad) / 2)


def test_screens_only_see_prices_up_to_the_replayed_day(benchmark):
    # Above its 200-day average for the whole period, then collapses in the last 5 days.
    closes = np.concatenate([np.linspace(100, 200, 595), np.full(5, 50.0)])
    universe = {"FALL": make_stock("FALL", closes, revenue_growth=0.1)}

    result = run_backtest(universe, benchmark, CONFIG, months=2)

    assert result.picks["date"].iloc[0] == result.start
    assert result.picks["return_5d"].iloc[0] > 0


def test_picks_too_recent_for_a_horizon_are_left_out_of_it(universe, benchmark):
    result = run_backtest(universe, benchmark, CONFIG, months=2, horizons=(5, 25))
    middle = result.picks.iloc[1]
    summary = result.summary().set_index("horizon")

    assert pd.notna(middle["return_5d"]) and pd.isna(middle["return_25d"])
    assert result.picks.iloc[-1].filter(like="_5d").isna().all()
    assert summary.loc[5, "picks"] == 2
    assert summary.loc[25, "picks"] == 1
    assert summary.loc[5, "in_profit"] == 1.0
    assert summary.loc[5, "beat_nifty"] == 0.0  # identical to the benchmark, not above it


def test_historical_pe_is_rescaled_by_price(benchmark):
    # Price doubles over the period, so the P/E two months ago was well below today's 30.
    closes = np.linspace(100, 200, 600)
    universe = {
        "CHEAP": make_stock("CHEAP", closes, pe=30.0, sector="Tech"),
        "PEER1": make_stock("PEER1", np.full(600, 100.0), pe=29.5, sector="Tech"),
        "PEER2": make_stock("PEER2", np.full(600, 100.0), pe=29.8, sector="Tech"),
    }
    config = {"min_screens_passed": 1, "screeners": [{"name": "pe_below_sector_median"}]}

    result = run_backtest(universe, benchmark, config, months=2)

    assert "CHEAP" in set(result.picks["ticker"])


def test_no_benchmark_raises(universe):
    with pytest.raises(RuntimeError):
        run_backtest(universe, None, CONFIG)


def test_format_includes_disclaimer_and_limits(universe, benchmark):
    text = format_backtest(run_backtest(universe, benchmark, CONFIG, months=2))
    assert DISCLAIMER in text
    assert "Yahoo has no past fundamentals" in text
    assert "20 days" in text

    empty = format_backtest(run_backtest({"BAD": universe["BAD"]}, benchmark, CONFIG, months=2))
    assert DISCLAIMER in empty
    assert "No stock passed the screens" in empty


def test_cli_backtest_prints_report_and_writes_csv(monkeypatch, tmp_path, capsys, uptrend, crash):
    prices = {
        "GOOD.NS": make_prices(uptrend),
        "BAD.NS": make_prices(crash),
        BENCHMARK_TICKER: make_prices(uptrend * 100),
    }
    growth = {"GOOD.NS": 0.2, "BAD.NS": -0.2}
    monkeypatch.setattr(MarketData, "_download", lambda self, ts: {t: prices[t] for t in ts})
    monkeypatch.setattr(
        MarketData,
        "get_fundamentals",
        lambda self, t, refresh=False: {"revenue_growth": growth[t]},
    )
    monkeypatch.setattr(MarketData, "get_fundamental_history", lambda self, t, refresh=False: {})
    monkeypatch.setattr(cli, "Cache", lambda path: Cache(":memory:"))
    config = tmp_path / "screeners.json"
    config.write_text(
        '{"universe": "custom", "tickers": ["GOOD", "BAD"], "min_screens_passed": 2,'
        ' "screeners": [{"name": "above_sma"}, {"name": "positive_revenue_growth"}]}'
    )
    out = tmp_path / "picks.csv"

    code = cli.main(["backtest", "--months", "2", "--config", str(config), "--csv", str(out)])

    assert not code
    assert DISCLAIMER in capsys.readouterr().out
    assert list(pd.read_csv(out)["ticker"].unique()) == ["GOOD.NS"]


def test_cli_rejects_replays_longer_than_the_price_history_supports():
    with pytest.raises(SystemExit):
        cli.main(["backtest", "--months", "48"])


def test_too_little_price_history_raises(benchmark):
    short = {"GOOD": make_stock("GOOD", np.linspace(100, 200, 600), revenue_growth=0.2)}
    with pytest.raises(RuntimeError, match="too late"):
        run_backtest(short, benchmark.tail(100), CONFIG, months=2)


def test_stocks_with_short_price_history_are_counted_and_reported(universe, benchmark):
    short = {t: replace(stock, prices=stock.prices.iloc[-100:]) for t, stock in universe.items()}

    config = {"min_screens_passed": 1, "screeners": [{"name": "positive_revenue_growth"}]}

    result = run_backtest(short, benchmark, config, months=2)

    assert result.short_stocks == 2
    assert "2 of 2 stocks have too little price history" in format_backtest(result)
    # Also said when the short history is why nothing passed (the 200-day average needs it).
    empty = run_backtest(short, benchmark, CONFIG, months=2)
    assert empty.picks.empty
    assert "2 of 2 stocks have too little price history" in format_backtest(empty)


def test_cli_downloads_longer_prices_when_the_cache_is_too_short(
    monkeypatch, universe, benchmark, capsys
):
    refreshes = []

    def load_universe(self, tickers, refresh=False):
        refreshes.append(refresh)
        if refresh:
            return universe
        return {t: replace(s, prices=s.prices.iloc[-100:]) for t, s in universe.items()}

    monkeypatch.setattr(MarketData, "load_universe", load_universe)
    monkeypatch.setattr(
        MarketData, "get_prices", lambda self, tickers, refresh=False: {BENCHMARK_TICKER: benchmark}
    )
    monkeypatch.setattr(MarketData, "get_fundamental_history", lambda self, t, refresh=False: {})
    monkeypatch.setattr(cli, "Cache", lambda path: Cache(":memory:"))

    assert cli.main(["backtest", "--months", "2"]) == 0
    assert refreshes == [False, True]
    assert "too little price history" not in capsys.readouterr().out


def test_dated_fundamentals_replace_todays_values(universe, benchmark):
    # GOOD's growth only turned positive on 2025-01-10; BAD's history has nothing usable.
    histories = {
        "GOOD": {
            "eps": [],
            "revenue_growth": [["2024-06-01", -0.1, "a"], ["2025-01-10", 0.3, "q"]],
            "debt_to_equity": [],
        },
        "BAD": {"eps": [], "revenue_growth": [], "debt_to_equity": []},
    }

    result = run_backtest(universe, benchmark, CONFIG, months=2, histories=histories)

    assert result.picks["date"].iloc[0] == "2025-01-10"
    assert (result.stocks, result.dated_stocks) == (2, 1)
    assert "For 1 of 2 stocks" in format_backtest(result)


def test_eps_history_far_from_yahoos_pe_is_ignored(benchmark, caplog):
    closes = np.full(600, 100.0)
    quarters = [["2024-03-01", 1.0], ["2024-06-01", 1.0], ["2024-09-01", 1.0], ["2024-12-01", 1.0]]
    history = {"eps": quarters, "revenue_growth": [], "debt_to_equity": []}
    universe = {
        # Dated P/E is 100 / 4 = 25: matches RIGHT's Yahoo P/E, not WRONG's.
        "RIGHT": make_stock("RIGHT", closes, pe=24.0, sector="Tech"),
        "WRONG": make_stock("WRONG", closes, pe=5.0, sector="Tech"),
        "PEER": make_stock("PEER", closes, pe=40.0, sector="Tech"),
        "PEER2": make_stock("PEER2", closes, pe=50.0, sector="Tech"),
    }
    config = {"min_screens_passed": 1, "screeners": [{"name": "pe_below_sector_median"}]}

    result = run_backtest(
        universe, benchmark, config, months=1, histories={"RIGHT": history, "WRONG": history}
    )

    assert set(result.picks["ticker"]) == {"RIGHT"}
    assert "Ignoring EPS history for WRONG" in caplog.text
