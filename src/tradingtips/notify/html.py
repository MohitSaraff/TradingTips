"""Build the formatted (HTML) version of the digest for channels that can show one.

The plain-text digest stays the source of truth: its headings and bullets are turned into HTML,
and the swing setups are laid out from the program's own numbers with a chart for each.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from html import escape
from urllib.parse import quote

from tradingtips.notify.base import RichMessage
from tradingtips.swing import NEWS_NOTE, SETUP_LABELS, SwingScan, SwingSetup, format_swing_section

_FONT = "font-family:Arial,Helvetica,sans-serif"
_H1 = f"{_FONT};font-size:20px;color:#111827;margin:0 0 12px"
_H2 = f"{_FONT};font-size:16px;color:#111827;border-bottom:2px solid #e5e7eb;padding-bottom:4px"
_H3 = f"{_FONT};font-size:15px;color:#1d4ed8;margin:18px 0 6px"
_TEXT = f"{_FONT};font-size:14px;line-height:1.5;color:#1f2937"
_CELL = f"{_FONT};font-size:13px;padding:6px 10px;border:1px solid #e5e7eb;text-align:left"
_LINK = "color:#1d4ed8"


def chart_url(ticker: str) -> str:
    return f"https://finance.yahoo.com/quote/{quote(ticker)}/chart"


def _chart_link(ticker: str, label: str = "Open live chart") -> str:
    return f'<a href="{chart_url(ticker)}" style="{_LINK}">{label}</a>'


def _is_heading(line: str) -> bool:
    # "CONCEPT OF THE DAY: P/E ratio" and "SWING SETUPS (practice only)" are headings too.
    lead = re.split(r"[:(]", line, maxsplit=1)[0]
    letters = [char for char in lead if char.isalpha()]
    return len(letters) >= 4 and len(line) <= 90 and all(char.isupper() for char in letters)


def _ticker_in(line: str, tickers: Iterable[str]) -> str | None:
    tickers = list(tickers)
    # Full symbols first, so "INFY.BO" is not taken for INFY.NS written without its suffix.
    for names in (tickers, [ticker.removesuffix(".NS") for ticker in tickers]):
        for ticker, name in zip(tickers, names, strict=True):
            if re.search(rf"(?<![\w&-]){re.escape(name)}(?![\w&-]|\.\w)", line):
                return ticker
    return None


def text_to_html(text: str, tickers: Iterable[str] = ()) -> str:
    """Turn the digest's plain text (CAPITAL headings, numbered stocks, "-" bullets) into HTML.

    A heading that names one of ``tickers`` gets a link to that stock's chart.
    """
    tickers = sorted(tickers, key=len, reverse=True)
    parts: list[str] = []
    in_list = False

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            parts.append("</ul>")
            in_list = False

    for raw in text.splitlines():
        line = raw.strip()
        indent = len(raw) - len(raw.lstrip())
        if not line:
            close_list()
            continue
        numbered = re.match(r"\d+\.\s+\S", line) is not None
        if line.startswith("- "):
            if not in_list:
                parts.append(f'<ul style="{_TEXT};margin:4px 0;padding-left:22px">')
                in_list = True
            margin = ";margin-left:18px" if indent >= 2 else ""
            parts.append(f'<li style="margin-bottom:3px{margin}">{escape(line[2:])}</li>')
            continue
        close_list()
        if numbered or _is_heading(line):
            ticker = _ticker_in(line, tickers)
            link = (
                f' <span style="font-size:12px;font-weight:normal">{_chart_link(ticker)}</span>'
                if ticker
                else ""
            )
            style = _H3 if numbered or ticker else _H2
            tag = "h3" if numbered or ticker else "h2"
            parts.append(f'<{tag} style="{style}">{escape(line)}{link}</{tag}>')
        else:
            parts.append(f'<p style="{_TEXT};margin:6px 0">{escape(line)}</p>')
    close_list()
    return "\n".join(parts)


def _setup_html(rank: int, setup: SwingSetup, image: str | None) -> str:
    rows = [
        ("Entry (near last close)", f"₹{setup.close:,.2f}", ""),
        ("Stop-loss", f"₹{setup.stop:,.2f}", f"risk {setup.risk_pct:.1%}"),
        (
            "Target",
            f"₹{setup.target:,.2f}",
            f"reward {setup.reward_pct:.1%} ({setup.reward_to_risk:g} times the risk)",
        ),
        ("Resistance", f"₹{setup.resistance:,.2f}", "highest price of the previous 20 days"),
        ("Support", f"₹{setup.support:,.2f}", "lowest price of the last 10 days"),
        (
            "Trend",
            "Up",
            f"50-day average ₹{setup.sma50:,.2f} is above the 200-day ₹{setup.sma200:,.2f}",
        ),
        ("Time limit", f"{setup.max_hold_days} trading days", "exit if neither level is reached"),
    ]
    colours = {"Stop-loss": "#dc2626", "Target": "#15803d"}
    table = "".join(
        f'<tr><td style="{_CELL};background:#f9fafb">{escape(name)}</td>'
        f'<td style="{_CELL};font-weight:bold;color:{colours.get(name, "#111827")}">'
        f'{escape(value)}</td><td style="{_CELL};color:#6b7280">{escape(note)}</td></tr>'
        for name, value, note in rows
    )
    name = setup.ticker.removesuffix(".NS")
    chart = (
        f'<img src="cid:{image}" alt="Price chart of {escape(name)} with its levels" width="640" '
        'style="max-width:100%;height:auto;border:1px solid #e5e7eb;margin:8px 0">'
        if image
        else ""
    )
    news = (
        f'<p style="{_TEXT};margin:6px 0 2px">{escape(NEWS_NOTE)}</p>'
        f'<ul style="{_TEXT};margin:0 0 8px;padding-left:20px">'
        + "".join(f"<li>{escape(headline)}</li>" for headline in setup.news)
        + "</ul>"
        if setup.news
        else ""
    )
    return (
        f'<h3 style="{_H3}">{rank}. {escape(name)} - {SETUP_LABELS[setup.kind]} '
        f'<span style="font-size:12px;font-weight:normal">{_chart_link(setup.ticker)}</span></h3>'
        f'<p style="{_TEXT};margin:6px 0">What happened: the stock {escape(setup.reason)}.</p>'
        f'<table style="border-collapse:collapse;margin:8px 0">{table}</table>{chart}{news}'
    )


def swing_to_html(scan: SwingScan, charts: dict[str, bytes]) -> tuple[str, dict[str, bytes]]:
    """The swing section as HTML, plus the chart images it refers to (content id -> PNG)."""
    text = format_swing_section(scan)
    if not scan.setups:
        return text_to_html(text), {}
    intro, _, rest = text.partition("\n\n")
    closing = rest.rpartition("\n\n")[2]
    images: dict[str, bytes] = {}
    blocks = [text_to_html(intro)]
    for rank, setup in enumerate(scan.setups, start=1):
        image = None
        if setup.ticker in charts:
            image = f"chart{rank}@tradingtips"
            images[image] = charts[setup.ticker]
        blocks.append(_setup_html(rank, setup, image))
    blocks.append(text_to_html(closing))
    return "\n".join(blocks), images


def build_rich_digest(
    title: str,
    body: str,
    tickers: Iterable[str] = (),
    swing: SwingScan | None = None,
    charts: dict[str, bytes] | None = None,
) -> RichMessage:
    """The formatted digest: ``body`` is the written part, without the swing section."""
    swing_html, images = swing_to_html(swing, charts or {}) if swing else ("", {})
    html = "\n".join(
        [
            f'<h1 style="{_H1}">{escape(title)}</h1>',
            text_to_html(body, tickers),
            swing_html,
        ]
    )
    return RichMessage(html, images)
