from __future__ import annotations

import pandas as pd
import pytest

from tests.conftest import make_prices
from tradingtips.data import Cache, MarketData, resolve_universe
from tradingtips.data.market import normalise_fundamentals, parse_headlines, split_download
from tradingtips.data.universe import NIFTY50, to_yahoo


def test_to_yahoo_adds_ns_suffix_once():
    assert to_yahoo("reliance") == "RELIANCE.NS"
    assert to_yahoo("TCS.NS") == "TCS.NS"
    assert to_yahoo("^NSEI") == "^NSEI"


def test_resolve_universe():
    assert len(NIFTY50) == len(set(NIFTY50)) == 50
    assert resolve_universe("nifty50", ["INFY", "ZYDUSLIFE"]).count("INFY.NS") == 1
    assert resolve_universe("custom", ["INFY"]) == ["INFY.NS"]
    with pytest.raises(ValueError):
        resolve_universe("custom", [])
    with pytest.raises(ValueError):
        resolve_universe("sensex")


def test_cache_round_trips_prices_and_documents():
    cache = Cache(":memory:")
    prices = make_prices([10, 11, 12])
    assert cache.load_prices("A.NS") is None
    cache.save_prices("A.NS", prices)
    pd.testing.assert_frame_equal(cache.load_prices("A.NS"), prices, check_freq=False)
    assert cache.load_prices("A.NS", max_age_seconds=-1) is None  # expired

    cache.save_document("fundamentals", "A.NS", {"pe": 12.5})
    assert cache.load_document("fundamentals", "A.NS") == {"pe": 12.5}
    assert cache.load_document("fundamentals", "B.NS") is None


def test_cache_persists_to_disk(tmp_path):
    path = tmp_path / "nested" / "cache.sqlite"
    first = Cache(path)
    first.save_prices("A.NS", make_prices([1, 2]))
    first.close()
    assert len(Cache(path).load_prices("A.NS")) == 2


def test_split_download_handles_multiindex_and_missing_tickers():
    a = make_prices([1, 2, 3])
    b = a.copy()
    b[:] = float("nan")  # Yahoo returned nothing for this ticker
    raw = pd.concat({"A.NS": a, "B.NS": b}, axis=1)
    frames = split_download(raw, ["A.NS", "B.NS", "C.NS"])
    assert list(frames) == ["A.NS"]
    assert list(frames["A.NS"].columns) == ["Open", "High", "Low", "Close", "Volume"]


def test_normalise_fundamentals_drops_missing():
    info = {"trailingPE": 20.0, "returnOnEquity": None, "sector": "Energy", "junk": 1}
    assert normalise_fundamentals(info) == {"pe": 20.0, "sector": "Energy"}


def test_parse_headlines_supports_both_payload_shapes():
    items = [{"content": {"title": "New shape"}}, {"title": "Old shape"}, {"title": "Old shape"}]
    assert parse_headlines(items) == ["New shape", "Old shape"]


def test_market_data_uses_cache_and_skips_failed_tickers(monkeypatch):
    market = MarketData(Cache(":memory:"))
    calls = []

    def fake_download(tickers):
        calls.append(list(tickers))
        return {t: make_prices([1, 2, 3]) for t in tickers if t != "BAD.NS"}

    monkeypatch.setattr(market, "_download", fake_download)
    first = market.get_prices(["A.NS", "BAD.NS"])
    assert list(first) == ["A.NS"]
    assert calls == [["A.NS", "BAD.NS"], ["BAD.NS"]]  # batch, then a single retry

    calls.clear()
    market.get_prices(["A.NS"])
    assert calls == []  # served from cache


def test_unfinished_daily_bar_is_dropped_until_after_the_close():
    from datetime import datetime

    from tradingtips.data.market import IST, drop_unfinished_bar

    prices = make_prices([1, 2, 3], end="2025-01-31")
    during_session = datetime(2025, 1, 31, 14, 0, tzinfo=IST)
    after_close = datetime(2025, 1, 31, 16, 15, tzinfo=IST)
    assert len(drop_unfinished_bar(prices, during_session)) == 2
    assert len(drop_unfinished_bar(prices, after_close)) == 3
    assert len(drop_unfinished_bar(prices, datetime(2025, 2, 3, 10, 0, tzinfo=IST))) == 3


def test_prices_cached_before_the_close_expire_once_the_daily_bar_is_final():
    from datetime import datetime

    from tradingtips.data.market import IST, PRICE_TTL, price_cache_max_age

    assert price_cache_max_age(datetime(2025, 1, 31, 14, 0, tzinfo=IST)) == PRICE_TTL
    # At 16:15 a cache written at 14:00 (2h15m old) is older than the 30 minutes allowed.
    assert price_cache_max_age(datetime(2025, 1, 31, 16, 15, tzinfo=IST)) == 30 * 60
    assert price_cache_max_age(datetime(2025, 1, 31, 23, 0, tzinfo=IST)) == PRICE_TTL


def test_saving_prices_replaces_the_previous_history():
    cache = Cache(":memory:")
    cache.save_prices("X.NS", make_prices([1.0, 2.0, 3.0, 4.0]))
    cache.save_prices("X.NS", make_prices([30.0, 40.0]))

    assert list(cache.load_prices("X.NS")["Close"]) == [30.0, 40.0]


def test_missing_daily_sessions_are_rebuilt_from_hourly_bars():
    from tradingtips.data.market import daily_from_intraday, fill_missing_sessions

    hours = pd.to_datetime(["2025-01-31 09:15", "2025-01-31 12:15", "2025-01-31 15:15"])
    hourly = pd.DataFrame(
        {
            "Open": [10.0, 11.0, 12.0],
            "High": [11.0, 13.0, 12.5],
            "Low": [9.5, 10.5, 11.5],
            "Close": [11.0, 12.0, 12.25],
            "Volume": [100.0, 200.0, 300.0],
        },
        index=hours,
    )
    rebuilt = daily_from_intraday(hourly)
    assert rebuilt.loc["2025-01-31"].tolist() == [10.0, 13.0, 9.5, 12.25, 600.0]

    daily = make_prices([1, 2, 3], end="2025-01-30")
    filled = fill_missing_sessions(daily, rebuilt)
    assert filled.index[-1] == pd.Timestamp("2025-01-31") and filled["Close"].iloc[-1] == 12.25
    assert fill_missing_sessions(filled, rebuilt).equals(filled)
    assert fill_missing_sessions(daily, rebuilt.iloc[:0]).equals(daily)


def test_partial_intraday_session_is_not_used_as_a_daily_close():
    from tradingtips.data.market import daily_from_intraday

    hours = pd.to_datetime(["2025-01-31 09:15", "2025-01-31 14:15"])
    hourly = pd.DataFrame(
        {
            "Open": [10.0, 11.0],
            "High": [11.0, 12.0],
            "Low": [9.0, 10.0],
            "Close": [11.0, 11.5],
            "Volume": [100.0, 200.0],
        },
        index=hours,
    )
    assert daily_from_intraday(hourly).empty


def test_split_download_converts_timestamps_to_ist():
    index = pd.DatetimeIndex(["2025-01-31 09:45"], tz="UTC")
    raw = pd.DataFrame(
        {"Open": [1.0], "High": [1.0], "Low": [1.0], "Close": [1.0], "Volume": [1.0]}, index=index
    )
    frame = split_download(raw, ["A.NS"])["A.NS"]
    assert frame.index[0] == pd.Timestamp("2025-01-31 15:15")
