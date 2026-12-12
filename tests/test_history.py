from __future__ import annotations

import pandas as pd
import pytest

from tradingtips.data import Cache, MarketData
from tradingtips.data.history import build_history, fundamentals_as_of


def statement(rows: dict[str, dict[str, float]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows).T
    frame.columns = pd.to_datetime(frame.columns)
    return frame


@pytest.fixture
def earnings():
    # Announced in the evening, Indian time; Yahoo reports the timestamps in New York time.
    index = pd.DatetimeIndex(
        ["2023-07-20 10:00", "2023-10-19 10:00", "2024-01-18 10:00", "2024-04-25 10:00"],
        tz="America/New_York",
    ).append(pd.DatetimeIndex(["2024-07-18 10:00"], tz="America/New_York"))
    return pd.DataFrame({"Reported EPS": [2.0, 3.0, 4.0, 1.0, None]}, index=index)


@pytest.fixture
def history(earnings):
    income = statement({"Total Revenue": {"2023-03-31": 100.0, "2024-03-31": 120.0}})
    quarterly = statement({"Operating Revenue": {"2023-03-31": 30.0, "2024-03-31": 27.0}})
    balance = statement(
        {
            "Total Debt": {"2023-03-31": 50.0, "2024-03-31": 30.0},
            "Stockholders Equity": {"2023-03-31": 100.0, "2024-03-31": 100.0},
        }
    )
    return build_history(earnings, income, quarterly, balance, None)


def test_eps_is_usable_the_day_after_its_announcement(history):
    assert history["eps"][0] == ["2023-07-21", 2.0]
    assert len(history["eps"]) == 4  # the unreported upcoming quarter is dropped


def test_pe_needs_four_announced_quarters(history):
    before = fundamentals_as_of(history, pd.Timestamp("2024-04-25"), 200.0)
    after = fundamentals_as_of(history, pd.Timestamp("2024-04-26"), 200.0)

    assert "pe" not in before
    assert after["pe"] == pytest.approx(200.0 / (2 + 3 + 4 + 1))


def test_statements_are_dated_by_the_announcement_after_the_period(history):
    # Usable the day after the first results announcement that follows each year end.
    assert history["debt_to_equity"] == [["2023-07-21", 50.0], ["2024-04-26", 30.0]]
    assert fundamentals_as_of(history, pd.Timestamp("2024-04-25"), 1.0)["debt_to_equity"] == 50.0
    assert fundamentals_as_of(history, pd.Timestamp("2023-07-20"), 1.0) == {}


def test_recent_quarterly_growth_is_preferred_to_annual(history):
    assert fundamentals_as_of(history, pd.Timestamp("2024-05-01"), 1.0)[
        "revenue_growth"
    ] == pytest.approx(27 / 30 - 1)
    # Once the quarterly figure is stale, fall back to the latest annual growth.
    assert fundamentals_as_of(history, pd.Timestamp("2025-03-01"), 1.0)[
        "revenue_growth"
    ] == pytest.approx(0.2)


def test_negative_trailing_earnings_give_no_pe():
    history = {"eps": [[f"2024-0{m}-01", -1.0] for m in (1, 3, 5, 7)]}
    assert fundamentals_as_of(history, pd.Timestamp("2024-08-01"), 100.0) == {}


def test_empty_inputs_give_empty_history():
    assert build_history(None) == {"eps": [], "revenue_growth": [], "debt_to_equity": []}


def test_market_data_caches_fundamental_history(monkeypatch, earnings):
    import yfinance

    calls = []

    class FakeTicker:
        income_stmt = quarterly_income_stmt = balance_sheet = quarterly_balance_sheet = None

        def __init__(self, ticker):
            calls.append(ticker)

        def get_earnings_dates(self, limit):
            return earnings

    monkeypatch.setattr(yfinance, "Ticker", FakeTicker)
    market = MarketData(Cache(":memory:"))

    first = market.get_fundamental_history("X.NS")
    second = market.get_fundamental_history("X.NS")

    assert first == second and len(first["eps"]) == 4
    assert calls == ["X.NS"]


def test_statement_without_an_announcement_assumes_a_reporting_delay():
    balance = statement(
        {"Total Debt": {"2024-03-31": 30.0}, "Stockholders Equity": {"2024-03-31": 100.0}}
    )
    assert build_history(None, balance=balance)["debt_to_equity"] == [["2024-05-31", 30.0]]
