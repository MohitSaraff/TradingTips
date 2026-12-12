from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tests.conftest import make_prices
from tradingtips import cli
from tradingtips.agent import build_digest
from tradingtips.data import BENCHMARK_TICKER, MarketData, resolve_universe
from tradingtips.disclaimer import DISCLAIMER
from tradingtips.swing import (
    DEFAULT_SWING_CONFIG,
    SwingScan,
    find_setups,
    format_swing_backtest,
    format_swing_section,
    levels,
    run_swing_backtest,
    simulate_trade,
    swing_settings,
)

SETTINGS = swing_settings({"swing": {}})


def breakout_prices(after=(), volume=3_000_000.0) -> pd.DataFrame:
    """A steady climb, a flat 25-day base under 200, then a high-volume close above it."""
    closes = np.concatenate([np.linspace(100, 198, 240), np.full(25, 198.0), [203.0], after])
    frame = make_prices(closes)
    day = 265
    frame.iloc[day, frame.columns.get_loc("Volume")] = volume
    frame.iloc[day, frame.columns.get_loc("Open")] = 199.0
    return frame


def rising_market(rows: int) -> pd.DataFrame:
    return make_prices(np.linspace(20000, 25000, rows))


def falling_market(rows: int) -> pd.DataFrame:
    return make_prices(np.linspace(25000, 20000, rows))


def test_settings_are_off_without_a_swing_section_and_validated_with_one():
    assert swing_settings({}) is None
    assert swing_settings({"swing": {"enabled": False}}) is None
    assert swing_settings({"swing": {"top_n": 2}}) == {**DEFAULT_SWING_CONFIG, "top_n": 2}
    with pytest.raises(ValueError, match="Unknown swing setup"):
        swing_settings({"swing": {"setups": ["moon"]}})
    with pytest.raises(ValueError, match="must be positive"):
        swing_settings({"swing": {"reward_to_risk": 0}})


def test_midcap_universe_is_available():
    tickers = resolve_universe("midcap150")
    assert len(tickers) == 150 and "DIXON.NS" in tickers


def test_breakout_setup_has_stop_below_and_target_three_times_the_risk():
    prices = breakout_prices()
    scan = find_setups({"X.NS": prices}, rising_market(len(prices)), SETTINGS)

    assert scan.market_up is True
    (setup,) = scan.setups
    assert setup.kind == "breakout" and setup.date == "2025-01-31"
    assert setup.resistance == pytest.approx(198 * 1.01)
    assert setup.stop < setup.close < setup.target
    assert setup.target - setup.close == pytest.approx(3 * (setup.close - setup.stop))
    assert setup.volume_ratio == pytest.approx(3.0)


def test_no_breakout_without_volume():
    prices = breakout_prices(volume=1_000_000.0)
    scan = find_setups({"X.NS": prices}, rising_market(len(prices)), SETTINGS)
    assert [s.kind for s in scan.setups] != ["breakout"]


def test_no_setups_when_the_market_is_below_its_average():
    prices = breakout_prices()
    scan = find_setups({"X.NS": prices}, falling_market(len(prices)), SETTINGS)
    assert scan.market_up is False and scan.setups == []
    assert "below its 50-day average" in format_swing_section(scan)


def test_market_trend_unknown_without_benchmark():
    scan = find_setups({"X.NS": breakout_prices()}, None, SETTINGS)
    assert scan.market_up is None and scan.setups == []
    assert "could not be worked out" in format_swing_section(scan)


def test_stale_stock_is_ignored():
    fresh = make_prices(np.linspace(100, 110, 266))
    stale = breakout_prices().iloc[:-1]
    stale.iloc[-1] = breakout_prices().iloc[-1]
    scan = find_setups({"OLD.NS": stale, "NEW.NS": fresh}, rising_market(266), SETTINGS)
    assert all(s.ticker != "OLD.NS" for s in scan.setups)


def test_levels_use_only_past_data():
    prices = breakout_prices(after=np.linspace(204, 150, 30))
    full = levels(prices)
    cut = levels(prices.iloc[:266])
    pd.testing.assert_frame_equal(full.iloc[:266], cut)


def test_section_lists_levels_and_reality_check():
    prices = breakout_prices()
    scan = find_setups({"X.NS": prices}, rising_market(len(prices)), SETTINGS)
    text = format_swing_section(scan)
    (setup,) = scan.setups
    assert "1. X - Breakout" in text
    assert f"stop-loss ₹{setup.stop:,.2f}" in text and f"target ₹{setup.target:,.2f}" in text
    assert "Reality check" in text


def test_digest_appends_swing_section_inside_the_disclaimer():
    section = format_swing_section(SwingScan("2025-01-31", True, [], 3))
    digest = build_digest([], None, swing_section=section)
    assert digest.startswith(DISCLAIMER) and digest.endswith(DISCLAIMER)
    assert "SWING SETUPS TO STUDY" in digest
    assert "SWING SETUPS" not in build_digest([], None)


def _table(rows):
    index = pd.bdate_range("2025-01-01", periods=len(rows))
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=index)


def test_trade_exits_at_target():
    table = _table([(100, 100, 100, 100), (100, 101, 99, 100), (101, 116, 100, 115)])
    trade = simulate_trade(table, 0, 95.0, SETTINGS)
    assert trade["entry"] == 100 and trade["target"] == 115
    assert (trade["outcome"], trade["exit"], trade["days_held"]) == ("target", 115, 2)


def test_trade_exits_at_stop_and_stop_wins_a_two_sided_day():
    table = _table([(100, 100, 100, 100), (100, 120, 94, 110)])
    trade = simulate_trade(table, 0, 95.0, SETTINGS)
    assert (trade["outcome"], trade["exit"]) == ("stop", 95.0)


def test_gap_below_stop_exits_at_the_open():
    table = _table([(100, 100, 100, 100), (100, 101, 99, 100), (90, 91, 89, 90)])
    trade = simulate_trade(table, 0, 95.0, SETTINGS)
    assert (trade["outcome"], trade["exit"]) == ("stop", 90)


def test_trade_times_out_or_stays_open():
    rows = [(100, 101, 99, 100)] * 30
    settings = {**SETTINGS, "max_hold_days": 5}
    done = simulate_trade(_table(rows), 0, 95.0, settings)
    assert (done["outcome"], done["days_held"]) == ("time", 5)
    assert simulate_trade(_table(rows[:4]), 0, 95.0, settings)["outcome"] == "open"


def test_trade_skipped_when_open_makes_risk_too_big_or_missing():
    table = _table([(100, 100, 100, 100), (120, 121, 119, 120)])
    assert simulate_trade(table, 0, 95.0, SETTINGS) is None  # 20.8% risk
    assert simulate_trade(table, 1, 95.0, SETTINGS) is None  # no next day


def test_backtest_replays_the_breakout_and_counts_costs():
    prices = breakout_prices(after=np.linspace(205, 260, 20))
    result = run_swing_backtest({"X.NS": prices}, rising_market(len(prices)), SETTINGS, months=3)

    trade = result.closed[result.closed["setup"] == "breakout"].iloc[0]
    assert trade["signal_date"] == prices.index[265].strftime("%Y-%m-%d")
    assert trade["entry_date"] == prices.index[266].strftime("%Y-%m-%d")
    assert trade["outcome"] == "target"
    assert trade["return"] == pytest.approx(trade["exit"] / trade["entry"] - 1 - 0.0025)
    assert trade["rupees"] == pytest.approx(trade["return"] * 10_000)

    text = format_swing_backtest(result)
    assert text.startswith(DISCLAIMER) and "Breakout" in text and "not what one account" in text


def test_backtest_ignores_setups_in_a_falling_market_and_reports_none():
    prices = breakout_prices(after=np.linspace(205, 260, 20))
    result = run_swing_backtest({"X.NS": prices}, falling_market(len(prices)), SETTINGS, months=3)
    assert result.trades.empty
    assert "No finished trade" in format_swing_backtest(result)
    with pytest.raises(RuntimeError, match="No Nifty 50 prices"):
        run_swing_backtest({"X.NS": prices}, None, SETTINGS)


def test_cli_swing_commands(monkeypatch, tmp_path, capsys):
    stock = breakout_prices(after=np.linspace(205, 260, 20))
    prices = {"X.NS": stock, BENCHMARK_TICKER: rising_market(len(stock))}
    monkeypatch.setattr(
        MarketData, "_download", lambda self, ts: {t: prices[t] for t in ts if t in prices}
    )
    monkeypatch.setattr("tradingtips.pipeline.resolve_universe", lambda name: ["X.NS"])
    monkeypatch.setenv("TRADINGTIPS_CACHE_DB", str(tmp_path / "cache.sqlite"))
    monkeypatch.chdir(tmp_path)

    assert cli.main(["swing"]) == 0
    assert "SWING SETUPS TO STUDY" in capsys.readouterr().out

    out_file = tmp_path / "trades.csv"
    assert (
        cli.main(["swing-backtest", "--months", "3", "--hold", "10", "--csv", str(out_file)]) == 0
    )
    out = capsys.readouterr().out
    assert "exit after 10 trading days" in out and DISCLAIMER in out
    assert "X.NS" in out_file.read_text()


def test_backtest_matches_the_daily_scan_rules():
    prices = breakout_prices(after=np.linspace(205, 260, 20))
    market = rising_market(len(prices))
    wide = {**SETTINGS, "setups": ["breakout"], "min_risk_pct": 0.0}
    assert len(run_swing_backtest({"X.NS": prices}, market, wide, months=3).trades) == 1
    # The stop is too close at the close, so the daily scan would not have shown the setup.
    # It only fits after the next day's higher open.
    tight = {**wide, "min_risk_pct": 4.0}
    signal = levels(prices).iloc[265]
    assert (signal["close"] - signal["breakout_stop"]) / signal["close"] < 0.04
    assert (prices["Open"].iloc[266] - signal["breakout_stop"]) / prices["Open"].iloc[266] > 0.04
    assert run_swing_backtest({"X.NS": prices}, market, tight, months=3).trades.empty
    # Not enough history on the signal day.
    late = prices.iloc[60:]
    assert run_swing_backtest({"X.NS": late}, market, wide, months=3).trades.empty


def test_setup_on_the_exit_day_is_traded(monkeypatch):
    prices = make_prices(np.full(230, 100.0))
    table = pd.DataFrame(
        {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0}, index=prices.index
    ).assign(pullback=True, pullback_stop=95.0)
    monkeypatch.setattr("tradingtips.swing.levels", lambda frame: table)
    settings = {**SETTINGS, "setups": ["pullback"], "max_hold_days": 1}

    result = run_swing_backtest({"X.NS": prices}, rising_market(230), settings, months=1)

    days = list(prices.index.strftime("%Y-%m-%d"))
    entries = [days.index(day) for day in result.trades["entry_date"]]
    assert len(entries) > 5
    assert list(result.trades["exit_date"]) == list(result.trades["entry_date"])
    assert entries == list(range(entries[0], entries[0] + len(entries)))


def test_cli_redownloads_only_short_histories(monkeypatch, tmp_path, capsys):
    long = breakout_prices(after=np.linspace(205, 260, 60))
    calls = []

    def download(self, tickers):
        calls.append(list(tickers))
        frames = {
            "A.NS": long,
            "B.NS": long,
            "C.NS": long,
            BENCHMARK_TICKER: rising_market(len(long)),
        }
        if len(calls) == 1:
            frames["A.NS"] = long.iloc[-250:]
        return {t: frames[t] for t in tickers}

    monkeypatch.setattr(MarketData, "_download", download)
    monkeypatch.setattr(
        "tradingtips.pipeline.resolve_universe", lambda name: ["A.NS", "B.NS", "C.NS"]
    )
    monkeypatch.setenv("TRADINGTIPS_CACHE_DB", str(tmp_path / "cache.sqlite"))
    monkeypatch.chdir(tmp_path)

    assert cli.main(["swing-backtest", "--months", "3"]) == 0
    assert calls[1:] == [["A.NS"]]
    assert "3 stocks" in capsys.readouterr().out
