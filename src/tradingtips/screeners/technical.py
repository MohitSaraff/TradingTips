"""Price-based screeners."""

from __future__ import annotations

import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import SMAIndicator

from tradingtips.data.market import StockData
from tradingtips.screeners.base import Screener, register


def _closes(stock: StockData) -> pd.Series:
    if stock.prices.empty:
        return pd.Series(dtype=float)
    return stock.prices["Close"].dropna()


@register
class RsiOversold(Screener):
    """RSI below a threshold: the stock has fallen hard recently and *may* be due a bounce."""

    name = "rsi_oversold"

    def __init__(self, threshold: float = 30, window: int = 14) -> None:
        self.threshold = threshold
        self.window = window

    def evaluate(self, stock: StockData) -> tuple[float, str] | None:
        closes = _closes(stock)
        if len(closes) <= self.window:
            return None
        rsi = RSIIndicator(closes, window=self.window).rsi().iloc[-1]
        if pd.isna(rsi) or rsi >= self.threshold:
            return None
        score = (self.threshold - rsi) / self.threshold
        return score, f"RSI({self.window}) is {rsi:.1f}, below {self.threshold:g} (oversold)"


@register
class AboveSma(Screener):
    """Price above its N-day simple moving average: a long-term uptrend."""

    name = "above_sma"

    def __init__(self, window: int = 200) -> None:
        self.window = window

    def evaluate(self, stock: StockData) -> tuple[float, str] | None:
        closes = _closes(stock)
        if len(closes) < self.window:
            return None
        sma = SMAIndicator(closes, window=self.window).sma_indicator().iloc[-1]
        price = closes.iloc[-1]
        if pd.isna(sma) or sma <= 0 or price <= sma:
            return None
        gap = price / sma - 1
        # A 25%+ premium to the average scores the maximum.
        return gap / 0.25, (
            f"Price ₹{price:,.2f} is {gap:.1%} above its {self.window}-day average "
            f"(₹{sma:,.2f}), a long-term uptrend"
        )
