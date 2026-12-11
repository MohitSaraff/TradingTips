"""Stock universes. Tickers are NSE symbols; Yahoo Finance needs the ``.NS`` suffix."""

from __future__ import annotations

# Nifty 50 constituents. The index is rebalanced twice a year, so review this list occasionally
# or supply your own tickers in config/screeners.json.
NIFTY50: list[str] = [
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
    "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV", "BEL", "BHARTIARTL",
    "CIPLA", "COALINDIA", "DRREDDY", "EICHERMOT", "ETERNAL",
    "GRASIM", "HCLTECH", "HDFCBANK", "HDFCLIFE", "HEROMOTOCO",
    "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDUSINDBK", "INFY",
    "ITC", "JIOFIN", "JSWSTEEL", "KOTAKBANK", "LT",
    "M&M", "MARUTI", "NESTLEIND", "NTPC", "ONGC",
    "POWERGRID", "RELIANCE", "SBILIFE", "SBIN", "SHRIRAMFIN",
    "SUNPHARMA", "TATACONSUM", "TATASTEEL", "TCS", "TECHM",
    "TITAN", "TMPV", "TRENT", "ULTRACEMCO", "WIPRO",
]  # fmt: skip

UNIVERSES: dict[str, list[str]] = {"nifty50": NIFTY50}


def to_yahoo(symbol: str) -> str:
    """Normalise an NSE symbol to a Yahoo Finance ticker (``RELIANCE`` -> ``RELIANCE.NS``)."""
    symbol = symbol.strip().upper()
    if symbol.startswith("^") or symbol.endswith((".NS", ".BO")):
        return symbol
    return f"{symbol}.NS"


def resolve_universe(name: str = "nifty50", extra: list[str] | None = None) -> list[str]:
    """Return de-duplicated Yahoo tickers for a named universe plus any explicit tickers.

    If ``extra`` is given and ``name`` is ``"custom"``, only the explicit tickers are used.
    """
    key = (name or "custom").lower()
    if key != "custom" and key not in UNIVERSES:
        raise ValueError(f"Unknown universe {name!r}. Choose from: custom, {', '.join(UNIVERSES)}")
    symbols = [*UNIVERSES.get(key, []), *(extra or [])]
    if not symbols:
        raise ValueError("Universe is empty: set 'tickers' in the config or use 'nifty50'.")
    return list(dict.fromkeys(to_yahoo(s) for s in symbols))
