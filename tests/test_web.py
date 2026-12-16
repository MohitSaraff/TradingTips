from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from tests.conftest import make_prices
from tests.test_swing import breakout_prices, rising_market
from tradingtips.data.market import IST
from tradingtips.web.analysis import (
    breakouts_now,
    candles,
    clean,
    live_row,
    market_open,
    replay_summary,
    setup_progress,
    stock_snapshot,
    summarise_intraday,
)

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from tradingtips.web.app import create_app  # noqa: E402
from tradingtips.web.service import Service  # noqa: E402


def quote(price, session="2025-02-03", minutes=12 * 60, volume=500_000.0, high=None, low=None):
    return {
        "session": session,
        "time": "12:00",
        "price": price,
        "open": price,
        "high": high if high is not None else price,
        "low": low if low is not None else price,
        "volume": volume,
        "minutes": minutes,
    }


def test_clean_makes_values_json_safe():
    assert clean({"a": np.float64(1.5), "b": float("nan"), "c": [np.int64(2), np.bool_(True)]}) == {
        "a": 1.5,
        "b": None,
        "c": [2, True],
    }


def test_snapshot_of_a_steady_climb():
    snap = stock_snapshot(make_prices(np.linspace(100, 200, 260)))
    assert snap["date"] == "2025-01-31"
    assert snap["close"] == pytest.approx(200)
    assert snap["uptrend"] is True
    assert snap["sma50"] < snap["close"] and snap["sma200"] < snap["sma50"]
    assert snap["change_1y"] > 0.9
    assert snap["next_resistance"] == pytest.approx(202)  # highs are 1% above closes
    assert stock_snapshot(make_prices(np.linspace(100, 110, 20))) is None


def test_snapshot_with_less_than_200_days_has_no_trend():
    snap = stock_snapshot(make_prices(np.linspace(100, 120, 60)))
    assert snap["sma200"] is None and snap["uptrend"] is False


def test_live_row_ignores_quotes_from_the_last_close():
    snap = {"date": "2025-01-31", "close": 100.0, "next_resistance": 105.0, "usual_volume": 1e6}
    assert live_row(snap, quote(101, session="2025-01-31")) == {"live": False}
    row = live_row(snap, quote(106))
    assert row["live"] is True
    assert row["change"] == pytest.approx(0.06)
    assert row["above_resistance"] == pytest.approx(106 / 105 - 1)
    # 500k shares by 12:00 is 165/375 of the session, so about 1.14x the usual full day.
    assert row["volume_pace"] == pytest.approx(500_000 / (165 / 375) / 1e6)


def test_breakouts_now_splits_crossing_and_approaching():
    base = {"date": "2025-01-31", "close": 100.0, "next_resistance": 104.0, "usual_volume": 1e6}
    snapshots = {
        "CROSS.NS": {**base, "uptrend": True},
        "NEAR.NS": {**base, "uptrend": True},
        "FAR.NS": {**base, "uptrend": True},
        "DOWN.NS": {**base, "uptrend": False},
        "ALREADY.NS": {**base, "uptrend": True, "close": 105.0},
        "YESTERDAY.NS": {**base, "uptrend": True, "resistance": 99.0},
    }
    quotes = {
        "CROSS.NS": quote(105, volume=1_000_000),
        "NEAR.NS": quote(103),
        "FAR.NS": quote(99),
        "DOWN.NS": quote(106),
        "ALREADY.NS": quote(107),
        "YESTERDAY.NS": quote(105),
    }
    result = breakouts_now(snapshots, quotes)
    assert [r["symbol"] for r in result["crossing"]] == ["CROSS"]
    assert result["crossing"][0]["heavy_volume"] is True
    assert [r["symbol"] for r in result["approaching"]] == ["NEAR"]


def test_setup_progress_flags_a_touched_stop():
    setup = {"date": "2025-01-31", "close": 100.0, "stop": 95.0, "target": 115.0}
    assert setup_progress(setup, quote(101, session="2025-01-31")) == {"live": False}
    p = setup_progress(setup, quote(100, low=94))
    assert p["status"] == "below_stop" and p["position"] == pytest.approx(0.25)
    assert setup_progress(setup, quote(110, high=116))["status"] == "reached_target"
    near = {**setup, "kind": "near_breakout", "resistance": 104.0}
    assert setup_progress(near, quote(105))["status"] == "above_resistance"
    assert setup_progress({**near, "kind": "breakout"}, quote(105))["status"] == "watching"


def test_live_change_uses_the_session_before_the_quote_when_daily_data_lags():
    snap = {"date": "2025-01-30", "close": 100.0, "resistance": 103.0, "next_resistance": 103.0}
    snap.update(usual_volume=1e6, uptrend=True)
    lagging = {**quote(106), "prev_session": "2025-01-31", "prev_close": 104.0}
    row = live_row(snap, lagging)
    assert row["prev_close"] == 104.0 and row["change"] == pytest.approx(106 / 104 - 1)
    assert breakouts_now({"X.NS": snap}, {"X.NS": lagging})["crossing"] == []
    current = {**quote(106), "prev_session": "2025-01-30", "prev_close": 99.0}
    assert live_row(snap, current)["change"] == pytest.approx(0.06)  # official close preferred


def test_summarise_intraday_and_market_hours():
    index = pd.date_range("2025-02-03 09:15", periods=4, freq="5min")
    frame = pd.DataFrame(
        {
            "Open": [10.0, 11, 12, 13],
            "High": [11.0, 12, 13, 14],
            "Low": [9.0, 10, 11, 12],
            "Close": [10.5, 11.5, 12.5, np.nan],
            "Volume": [100.0, 200, 300, np.nan],
        },
        index=index,
    )
    q = summarise_intraday(frame)
    assert q["session"] == "2025-02-03" and q["time"] == "09:25"
    assert q["price"] == 12.5 and q["open"] == 10 and q["high"] == 13 and q["volume"] == 600
    assert market_open(datetime(2025, 2, 3, 10, 0, tzinfo=IST))
    assert not market_open(datetime(2025, 2, 3, 16, 0, tzinfo=IST))
    assert not market_open(datetime(2025, 2, 1, 10, 0, tzinfo=IST))  # Saturday


def test_candles_and_replay_summary():
    chart = candles(make_prices(np.linspace(100, 200, 260)), days=100)
    assert len(chart["candles"]) == 100 and len(chart["sma200"]) == 61  # from day 200
    trades = pd.DataFrame(
        {
            "setup": ["breakout", "breakout", "pullback"],
            "outcome": ["target", "stop", "open"],
            "return": [0.09, -0.03, 0.01],
            "days_held": [5, 3, 2],
            "rupees": [900.0, -300.0, 100.0],
        }
    )
    rows = {r["setup"]: r for r in replay_summary(trades)}
    assert rows["breakout"]["trades"] == 2 and rows["breakout"]["hit_target"] == 0.5
    assert rows["pullback"]["trades"] == 0
    assert rows["all"]["rupees"] == 600 and rows["all"]["still_open"] == 1


@pytest.fixture
def client(tmp_path, monkeypatch):
    service = Service(tmp_path / "cache.sqlite")
    prices = breakout_prices()
    service.load(
        {"X.NS": prices, "Y.NS": make_prices(np.linspace(100, 150, 300))},
        rising_market(len(prices)),
    )
    monkeypatch.setattr(service, "news", lambda ticker, limit=6: ["A headline"])
    monkeypatch.setattr(service, "company", lambda ticker: {"name": "X Ltd", "pe": 20.0})
    return TestClient(create_app(service, start=False))


def test_pages_render(client):
    for path in (
        "/",
        "/breakouts",
        "/screener",
        "/stock/X",
        "/track-record",
        "/long-term",
        "/learn",
        "/about",
    ):
        response = client.get(path)
        assert response.status_code == 200, path
        assert "Not financial advice" in response.text
    missing = client.get("/stock/NOPE")
    assert missing.status_code == 404 and "Page not found" in missing.text


def test_overview_lists_the_breakout(client):
    data = client.get("/api/overview").json()
    assert data["market"]["up"] is True
    setup = next(s for s in data["scan"]["setups"] if s["symbol"] == "X")
    assert setup["kind"] == "breakout" and setup["top"] is True
    assert setup["progress"] == {"live": False}
    assert data["status"]["daily_date"] == "2025-01-31"


def test_screener_stock_chart_and_track_record(client):
    rows = client.get("/api/screener").json()["rows"]
    assert {r["symbol"] for r in rows} == {"X", "Y"}
    stock = client.get("/api/stock/x").json()
    assert stock["setup"]["kind"] == "breakout"
    assert stock["news"] == ["A headline"] and stock["fundamentals"]["name"] == "X Ltd"
    assert len(stock["chart"]["candles"]) > 200
    assert len(stock["benchmark"]) == len(stock["chart"]["candles"])
    assert len(client.get("/api/chart/X?days=30").json()["candles"]) == 30
    assert client.get("/api/stock/NOPE").status_code == 404
    record = client.get("/api/track-record?months=3").json()
    assert record["stocks"] == 2 and {r["setup"] for r in record["summary"]} >= {"all"}
    assert client.get("/api/track-record?months=5").status_code == 400
    assert client.get("/api/live").json()["crossing"] == []


def test_api_waits_for_data(tmp_path):
    client = TestClient(create_app(Service(tmp_path / "cache.sqlite"), start=False))
    assert client.get("/api/overview").status_code == 503
    assert client.get("/api/long-term").status_code == 503
    assert client.get("/").status_code == 200


def test_site_password(tmp_path):
    client = TestClient(create_app(Service(tmp_path / "cache.sqlite"), start=False, password="pw"))
    assert client.get("/api/health").status_code == 200
    denied = client.get("/")
    assert denied.status_code == 401 and "Basic" in denied.headers["www-authenticate"]
    assert client.get("/api/overview").status_code == 401
    assert client.get("/", auth=("anyone", "wrong")).status_code == 401
    assert client.get("/", headers={"Authorization": "Basic !!"}).status_code == 401
    assert client.get("/", headers={"Authorization": b"Basic \xc3\xa9"}).status_code == 401
    assert client.get("/", auth=("anyone", "pw")).status_code == 200


def test_daily_refresh_due_when_the_previous_session_is_missing(tmp_path, monkeypatch):
    import tradingtips.web.service as service_module

    service = Service(tmp_path / "cache.sqlite")
    prices = breakout_prices()  # last close Friday 31 Jan 2025
    service.load({"X.NS": prices}, rising_market(len(prices)))
    service._jobs["daily"] = service.daily.loaded_at
    later = service.daily.loaded_at + 2 * 3600
    monkeypatch.setattr(service_module.clock, "time", lambda: later)
    monday_morning = datetime(2025, 2, 3, 11, 0, tzinfo=IST)
    tuesday_morning = datetime(2025, 2, 4, 11, 0, tzinfo=IST)
    assert not service.daily_due(monday_morning)  # Friday's close is the latest finished one
    assert service.daily_due(tuesday_morning)  # Monday's close is missing
