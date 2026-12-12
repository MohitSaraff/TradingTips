from __future__ import annotations

import pytest

from tests.conftest import make_stock
from tradingtips.screeners import SCREENERS, build_screeners, run_screens
from tradingtips.screeners.fundamental import LowDebt, PeBelowSectorMedian, PositiveRevenueGrowth
from tradingtips.screeners.technical import AboveSma, RsiOversold


def test_rsi_oversold(uptrend, crash):
    universe = {"UP.NS": make_stock("UP.NS", uptrend), "DOWN.NS": make_stock("DOWN.NS", crash)}
    hits = RsiOversold(threshold=30).run(universe)
    assert [h.ticker for h in hits] == ["DOWN.NS"]
    assert "oversold" in hits[0].reason
    assert 0 < hits[0].score <= 1


def test_above_sma(uptrend, crash):
    universe = {"UP.NS": make_stock("UP.NS", uptrend), "DOWN.NS": make_stock("DOWN.NS", crash)}
    hits = AboveSma(window=200).run(universe)
    assert [h.ticker for h in hits] == ["UP.NS"]
    assert "200-day" in hits[0].reason


def test_technical_screens_need_enough_history():
    short = {"NEW.NS": make_stock("NEW.NS", [100, 101, 102])}
    assert AboveSma(window=200).run(short) == []
    assert RsiOversold().run(short) == []


def test_pe_below_sector_median():
    universe = {
        "A.NS": make_stock("A.NS", [1], pe=10, sector="IT"),
        "B.NS": make_stock("B.NS", [1], pe=20, sector="IT"),
        "C.NS": make_stock("C.NS", [1], pe=30, sector="IT"),
        "LOSS.NS": make_stock("LOSS.NS", [1], pe=-5, sector="IT"),
        "LONE.NS": make_stock("LONE.NS", [1], pe=5, sector="Energy"),  # too few peers
        "NOPE.NS": make_stock("NOPE.NS", [1], sector="IT"),
    }
    hits = PeBelowSectorMedian().run(universe)
    assert [h.ticker for h in hits] == ["A.NS"]
    assert "IT sector median (20.0)" in hits[0].reason


def test_positive_revenue_growth_ranks_by_growth():
    universe = {
        "SLOW.NS": make_stock("SLOW.NS", [1], revenue_growth=0.05),
        "FAST.NS": make_stock("FAST.NS", [1], revenue_growth=0.25),
        "SHRINK.NS": make_stock("SHRINK.NS", [1], revenue_growth=-0.1),
        "UNKNOWN.NS": make_stock("UNKNOWN.NS", [1]),
    }
    assert [h.ticker for h in PositiveRevenueGrowth().run(universe)] == ["FAST.NS", "SLOW.NS"]


def test_low_debt():
    universe = {
        "SAFE.NS": make_stock("SAFE.NS", [1], debt_to_equity=20),
        "GEARED.NS": make_stock("GEARED.NS", [1], debt_to_equity=250),
    }
    assert [h.ticker for h in LowDebt(max_debt_to_equity=100).run(universe)] == ["SAFE.NS"]


def test_build_screeners_from_config():
    screeners = build_screeners([{"name": "rsi_oversold", "params": {"threshold": 25}}])
    assert screeners[0].threshold == 25
    assert {"rsi_oversold", "above_sma", "pe_below_sector_median"} <= set(SCREENERS)
    with pytest.raises(ValueError, match="Unknown screener"):
        build_screeners([{"name": "magic"}])


def test_run_screens_ranks_by_screens_passed(uptrend, crash):
    universe = {
        "BEST.NS": make_stock("BEST.NS", uptrend, revenue_growth=0.2, debt_to_equity=10),
        "OK.NS": make_stock("OK.NS", uptrend, revenue_growth=-0.2),
        "WEAK.NS": make_stock("WEAK.NS", crash, revenue_growth=-0.2, debt_to_equity=500),
    }
    screeners = build_screeners(
        [{"name": "above_sma"}, {"name": "positive_revenue_growth"}, {"name": "low_debt"}]
    )
    ranked = run_screens(universe, screeners)
    assert [c.ticker for c in ranked] == ["BEST.NS", "OK.NS"]
    assert ranked[0].screens == ["above_sma", "positive_revenue_growth", "low_debt"]
    assert ranked[0].price == pytest.approx(200.0)
    assert ranked[0].price_date == "2025-01-31"

    assert [c.ticker for c in run_screens(universe, screeners, min_screens_passed=2)] == ["BEST.NS"]
    assert len(run_screens(universe, screeners, top_n=1)) == 1


def test_top_n_zero_returns_nothing(uptrend):
    universe = {"UP.NS": make_stock("UP.NS", uptrend)}
    assert run_screens(universe, build_screeners([{"name": "above_sma"}]), top_n=0) == []
