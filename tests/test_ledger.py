from __future__ import annotations

import pytest

from tests.conftest import make_prices
from tradingtips.disclaimer import DISCLAIMER
from tradingtips.ledger import Ledger, Suggestion, build_report, format_report


def suggestion(ticker="A.NS", day="2025-01-10", entry=100.0, bench=20000.0):
    return Suggestion(day, ticker, entry, bench, "rsi_oversold", "RSI low, really")


def test_record_and_read_round_trip(tmp_path):
    ledger = Ledger(tmp_path / "ledger" / "suggestions.csv")
    assert ledger.read() == []
    added = ledger.record([suggestion("A.NS"), suggestion("B.NS")])
    assert len(added) == 2
    assert ledger.read() == added


def test_record_skips_tickers_inside_cooldown(tmp_path):
    ledger = Ledger(tmp_path / "suggestions.csv")
    ledger.record([suggestion("A.NS", "2025-01-10")])
    assert ledger.record([suggestion("A.NS", "2025-01-10")]) == []  # same day re-run
    assert ledger.record([suggestion("A.NS", "2025-01-20")], cooldown_days=30) == []
    assert len(ledger.record([suggestion("A.NS", "2025-02-20")], cooldown_days=30)) == 1
    assert len(ledger.record([suggestion("B.NS", "2025-01-20")], cooldown_days=30)) == 1
    assert [s.ticker for s in ledger.read()] == ["A.NS", "A.NS", "B.NS"]


def test_report_computes_returns_against_benchmark():
    suggestions = [
        suggestion("WIN.NS", "2025-01-10", entry=100.0, bench=20000.0),
        suggestion("LOSE.NS", "2025-01-17", entry=200.0, bench=21000.0),
        suggestion("GONE.NS", "2025-01-17", entry=50.0, bench=21000.0),
    ]
    prices = {"WIN.NS": make_prices([100, 120]), "LOSE.NS": make_prices([200, 180])}
    benchmark = make_prices([20000, 22000])  # latest close 22000 on 2025-01-31

    report = build_report(suggestions, prices, benchmark)

    assert report.count == 2
    assert report.unpriced == ["GONE.NS"]
    assert report.as_of == "2025-01-31"
    win, lose = report.positions.to_dict("records")
    assert win["return"] == pytest.approx(0.20)
    assert win["benchmark_return"] == pytest.approx(0.10)
    assert win["excess_return"] == pytest.approx(0.10)
    assert win["days_held"] == 21
    assert lose["return"] == pytest.approx(-0.10)
    assert lose["benchmark_return"] == pytest.approx(22000 / 21000 - 1, abs=1e-6)
    assert report.average_return == pytest.approx(0.05)
    assert report.win_rate == pytest.approx(0.5)
    assert report.beat_benchmark_rate == pytest.approx(0.5)


def test_format_report_includes_disclaimer_and_summary():
    report = build_report(
        [suggestion("WIN.NS")], {"WIN.NS": make_prices([100, 120])}, make_prices([20000, 22000])
    )
    text = format_report(report)
    assert text.startswith(DISCLAIMER)
    assert "WIN.NS" in text
    assert "+20.0%" in text and "+10.0%" in text
    assert "Average Nifty 50 return" in text


def test_format_report_when_empty():
    text = format_report(build_report([], {}, None))
    assert "No suggestions" in text
    assert DISCLAIMER in text


def test_report_is_not_distorted_by_a_stock_split():
    # Recorded at 1000 before a 1:10 split; Yahoo's history is now split-adjusted to 100.
    split = suggestion("SPLIT.NS", "2025-01-30", entry=1000.0, bench=20000.0)
    report = build_report(
        [split], {"SPLIT.NS": make_prices([100, 110])}, make_prices([20000, 20000])
    )
    (row,) = report.positions.to_dict("records")
    assert row["entry_price"] == pytest.approx(100.0)
    assert row["return"] == pytest.approx(0.10)


def test_report_uses_a_common_end_date_for_stock_and_benchmark():
    # The benchmark history stops a day earlier than the stock's.
    stock = make_prices([100, 110, 150])  # 29, 30, 31 Jan
    benchmark = make_prices([20000, 22000], end="2025-01-30")
    report = build_report([suggestion("A.NS", "2025-01-10")], {"A.NS": stock}, benchmark)
    (row,) = report.positions.to_dict("records")
    assert report.as_of == "2025-01-30"
    assert row["current_price"] == pytest.approx(110.0)
    assert row["return"] == pytest.approx(0.10)
    assert row["benchmark_return"] == pytest.approx(0.10)
