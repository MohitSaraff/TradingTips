"""Small price charts for the email: the last months of closes with the setup's levels."""

from __future__ import annotations

import io

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from tradingtips.swing import SETUP_LABELS, SwingSetup  # noqa: E402

CHART_DAYS = 120


def swing_chart(prices: pd.DataFrame, setup: SwingSetup) -> bytes:
    """A PNG of the closing price with support, resistance, stop-loss and target drawn on it."""
    closes = prices["Close"].dropna()
    average = closes.rolling(50).mean().iloc[-CHART_DAYS:]
    closes = closes.iloc[-CHART_DAYS:]
    fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=100)
    try:
        ax.plot(closes.index, closes.to_numpy(), color="#1f2937", linewidth=1.6, label="Close")
        ax.plot(
            average.index, average.to_numpy(), color="#9ca3af", linewidth=1.0, label="50-day avg"
        )
        levels = [
            ("Target", setup.target, "#15803d", "-"),
            ("Resistance", setup.resistance, "#2563eb", "--"),
            ("Support", setup.support, "#d97706", "--"),
            ("Stop-loss", setup.stop, "#dc2626", "-"),
        ]
        for _, price, colour, style in levels:
            ax.axhline(price, color=colour, linestyle=style, linewidth=1.1)
        # Labels sit beside their lines, pushed apart where two levels are close together.
        low, high = ax.get_ylim()
        gap = (high - low) * 0.075
        label_at = float("inf")
        for label, price, colour, _ in sorted(levels, key=lambda level: -level[1]):
            label_at = min(price, label_at - gap)
            ax.annotate(
                f"{label} {price:,.0f}",
                xy=(1.01, label_at),
                xycoords=("axes fraction", "data"),
                color=colour,
                fontsize=8,
                va="center",
            )
        ax.set_title(
            f"{setup.ticker.removesuffix('.NS')} - {SETUP_LABELS[setup.kind]} ({setup.date})",
            fontsize=10,
            loc="left",
        )
        ax.legend(loc="lower right", bbox_to_anchor=(1, 1), ncol=2, fontsize=7, frameon=False)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        ax.tick_params(labelsize=8)
        ax.grid(alpha=0.25)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        fig.autofmt_xdate(rotation=0, ha="center")
        fig.subplots_adjust(left=0.09, right=0.8, top=0.9, bottom=0.12)
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png")
        return buffer.getvalue()
    finally:
        plt.close(fig)
