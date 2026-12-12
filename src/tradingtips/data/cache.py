"""SQLite cache for price history and fundamentals."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

import pandas as pd

PRICE_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS prices (
    ticker TEXT NOT NULL,
    date TEXT NOT NULL,
    open REAL, high REAL, low REAL, close REAL, volume REAL,
    PRIMARY KEY (ticker, date)
);
CREATE TABLE IF NOT EXISTS documents (
    kind TEXT NOT NULL,
    ticker TEXT NOT NULL,
    fetched_at REAL NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (kind, ticker)
);
"""


class Cache:
    """A small SQLite-backed cache. Use ``":memory:"`` for an ephemeral cache in tests."""

    def __init__(self, path: str | Path = ".cache/market_data.sqlite") -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path))
        self._conn.executescript(_SCHEMA)

    def close(self) -> None:
        self._conn.close()

    # --- prices ---------------------------------------------------------------------------

    def save_prices(self, ticker: str, frame: pd.DataFrame) -> None:
        if frame.empty:
            return
        rows = [
            (ticker, pd.Timestamp(idx).strftime("%Y-%m-%d"), *(_num(row[c]) for c in PRICE_COLUMNS))
            for idx, row in frame.iterrows()
        ]
        with self._conn:
            # Replace the whole history: adjusted prices from different downloads must not mix.
            self._conn.execute("DELETE FROM prices WHERE ticker = ?", (ticker,))
            self._conn.executemany("INSERT OR REPLACE INTO prices VALUES (?,?,?,?,?,?,?)", rows)
            self._touch("prices", ticker)

    def load_prices(self, ticker: str, max_age_seconds: float | None = None) -> pd.DataFrame | None:
        """Return cached OHLCV, or ``None`` if absent or older than ``max_age_seconds``."""
        if not self._is_fresh("prices", ticker, max_age_seconds):
            return None
        frame = pd.read_sql_query(
            "SELECT date, open, high, low, close, volume FROM prices"
            " WHERE ticker = ? ORDER BY date",
            self._conn,
            params=(ticker,),
        )
        if frame.empty:
            return None
        frame["date"] = pd.to_datetime(frame["date"])
        frame = frame.set_index("date")
        frame.index.name = "Date"
        frame.columns = PRICE_COLUMNS
        return frame

    # --- JSON documents (fundamentals, news) ----------------------------------------------

    def save_document(self, kind: str, ticker: str, payload: Any) -> None:
        with self._conn:
            self._touch(kind, ticker, json.dumps(payload, default=str))

    def load_document(self, kind: str, ticker: str, max_age_seconds: float | None = None) -> Any:
        if not self._is_fresh(kind, ticker, max_age_seconds):
            return None
        row = self._conn.execute(
            "SELECT payload FROM documents WHERE kind = ? AND ticker = ?", (kind, ticker)
        ).fetchone()
        return json.loads(row[0]) if row else None

    # --- internals ------------------------------------------------------------------------

    def _touch(self, kind: str, ticker: str, payload: str = "") -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO documents VALUES (?,?,?,?)",
            (kind, ticker, time.time(), payload),
        )

    def _is_fresh(self, kind: str, ticker: str, max_age_seconds: float | None) -> bool:
        row = self._conn.execute(
            "SELECT fetched_at FROM documents WHERE kind = ? AND ticker = ?", (kind, ticker)
        ).fetchone()
        if row is None:
            return False
        return max_age_seconds is None or (time.time() - row[0]) <= max_age_seconds


def _num(value: Any) -> float | None:
    return None if pd.isna(value) else float(value)
