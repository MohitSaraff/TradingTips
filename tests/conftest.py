from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tradingtips.data.market import StockData


def make_prices(closes, end="2025-01-31") -> pd.DataFrame:
    closes = np.asarray(closes, dtype=float)
    index = pd.bdate_range(end=end, periods=len(closes), name="Date")
    return pd.DataFrame(
        {
            "Open": closes,
            "High": closes * 1.01,
            "Low": closes * 0.99,
            "Close": closes,
            "Volume": 1_000_000.0,
        },
        index=index,
    )


def make_stock(ticker, closes, **fundamentals) -> StockData:
    return StockData(ticker, make_prices(closes), fundamentals)


@pytest.fixture
def uptrend():
    """Steady climb: far above its 200-day average, RSI high."""
    return np.linspace(100, 200, 260)


@pytest.fixture
def crash():
    """Flat, then a sharp fall: RSI deeply oversold, below its 200-day average."""
    return np.concatenate([np.full(240, 100.0), np.linspace(99, 70, 20)])
