"""A CSV ledger of every suggestion, so it can be reviewed and version-controlled easily."""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, fields
from datetime import date, timedelta
from pathlib import Path


@dataclass(frozen=True)
class Suggestion:
    date: str  # ISO date of the closing price the signal was based on
    ticker: str
    entry_price: float
    benchmark_entry: float  # Nifty 50 close on the same date
    screens: str = ""
    reasons: str = ""


FIELDNAMES = [f.name for f in fields(Suggestion)]


class Ledger:
    def __init__(self, path: str | Path = "ledger/suggestions.csv") -> None:
        self.path = Path(path)

    def read(self) -> list[Suggestion]:
        if not self.path.is_file():
            return []
        with self.path.open(newline="", encoding="utf-8") as handle:
            return [
                Suggestion(
                    date=row["date"],
                    ticker=row["ticker"],
                    entry_price=float(row["entry_price"]),
                    benchmark_entry=float(row["benchmark_entry"]),
                    screens=row.get("screens", ""),
                    reasons=row.get("reasons", ""),
                )
                for row in csv.DictReader(handle)
            ]

    def record(self, suggestions: list[Suggestion], cooldown_days: int = 30) -> list[Suggestion]:
        """Append new suggestions and return the ones actually written.

        A ticker suggested within the last ``cooldown_days`` is skipped, so a stock that passes
        the screens many days in a row counts as one paper trade instead of many.
        """
        last_seen: dict[str, date] = {}
        for existing in self.read():
            seen = date.fromisoformat(existing.date)
            if existing.ticker not in last_seen or seen > last_seen[existing.ticker]:
                last_seen[existing.ticker] = seen

        added: list[Suggestion] = []
        for suggestion in suggestions:
            when = date.fromisoformat(suggestion.date)
            previous = last_seen.get(suggestion.ticker)
            if previous is not None and when - previous < timedelta(days=max(cooldown_days, 1)):
                continue
            last_seen[suggestion.ticker] = when
            added.append(suggestion)

        if added:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            is_new = not self.path.is_file() or self.path.stat().st_size == 0
            with self.path.open("a", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
                if is_new:
                    writer.writeheader()
                writer.writerows(asdict(s) for s in added)
        return added
