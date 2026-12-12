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

# Nifty Midcap 150 constituents (NSE list, December 2026). Rebalanced twice a year.
NIFTY_MIDCAP150: list[str] = [
    "360ONE", "AIAENG", "APLAPOLLO", "AUBANK", "ABBOTINDIA",
    "ATGL", "ABCAPITAL", "AJANTPHARM", "ALKEM", "ANTHEM",
    "APARINDS", "ASHOKLEY", "ASTERDM", "ASTRAL", "AUROPHARMA",
    "AIIL", "BAJAJHFL", "BALKRISIND", "BANKINDIA", "MAHABANK",
    "BERGEPAINT", "BDL", "BHARATFORG", "BHEL", "BHARTIHEXA",
    "GROWW", "BIOCON", "BLUESTARCO", "CRISIL", "COCHINSHIP",
    "COFORGE", "COLPAL", "CONCOR", "COROMANDEL", "DABUR",
    "DALBHARAT", "DIXON", "EMBASSY", "ENDURANCE", "ESCORTS",
    "EXIDEIND", "NYKAA", "FEDERALBNK", "FACT", "FORTIS",
    "GVT&D", "GMRAIRPORT", "GICRE", "GLAXO", "GLENMARK",
    "MEDANTA", "GODFRYPHLP", "GODREJIND", "GODREJPROP", "FLUOROCHEM",
    "HDBFS", "HAVELLS", "HEROMOTOCO", "HEXT", "HINDCOPPER",
    "HINDPETRO", "HUDCO", "ICICILIFE", "ICICIGI", "ICICIAMC",
    "IDFCFIRSTB", "ITCHOTELS", "INDIANB", "INDHOTEL", "IOB",
    "IRCTC", "IREDA", "INDUSTOWER", "INDUSINDBK", "NAUKRI",
    "IPCALAB", "JKCEMENT", "JSWENERGY", "JSWINFRA", "JSL",
    "JUBLFOOD", "KPRMILL", "KEI", "KALYANKJIL", "LTF",
    "LTTS", "LGEINDIA", "LICHSGFIN", "LAURUSLABS", "LENSKART",
    "LICI", "LINDEINDIA", "LLOYDSME", "LODHA", "LUPIN",
    "MRF", "M&MFIN", "MANKIND", "MARICO", "MFSL",
    "MEESHO", "MOTILALOFS", "MPHASIS", "MCX", "NHPC",
    "NLCINDIA", "NMDC", "NTPCGREEN", "NH", "NATIONALUM",
    "NAM-INDIA", "OBEROIRLTY", "OIL", "PAYTM", "OFSS",
    "POLICYBZR", "PIIND", "PAGEIND", "PATANJALI", "PERSISTENT",
    "PETRONET", "PHOENIXLTD", "PIRAMALFIN", "PREMIERENE", "PRESTIGE",
    "RECLTD", "RADICO", "RVNL", "SBICARD", "SRF",
    "SCHAEFFLER", "SHREECEM", "SAIL", "SUNDARMFIN", "SUPREMEIND",
    "SUZLON", "SWIGGY", "TATACOMM", "TATAINVEST", "THERMAX",
    "TORNTPOWER", "TIINDIA", "UNOMINDA", "UPL", "UBL",
    "UNITDSPR", "VMM", "VOLTAS", "WAAREEENER", "YESBANK",
]  # fmt: skip

UNIVERSES: dict[str, list[str]] = {"nifty50": NIFTY50, "midcap150": NIFTY_MIDCAP150}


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
