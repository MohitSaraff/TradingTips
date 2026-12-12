"""The hard-coded disclaimer attached to every user-facing output."""

from __future__ import annotations

from html import escape

DISCLAIMER = (
    "⚠️ NOT FINANCIAL ADVICE. This is an automated, educational research digest. "
    "It is not a recommendation to buy or sell any security. Screens can be wrong, data can be "
    "stale or inaccurate, and you can lose money in the stock market. Do your own research and "
    "consider consulting a SEBI-registered investment adviser before investing."
)

_RULE = "=" * 60
_HTML_OPEN = '<div style="max-width:700px;margin:0 auto">'


def with_disclaimer(text: str) -> str:
    """Wrap ``text`` with the disclaimer at the top and bottom.

    Idempotent, so an output can safely pass through more than one layer that enforces it.
    """
    body = text.strip()
    header = f"{DISCLAIMER}\n{_RULE}"
    footer = f"{_RULE}\n{DISCLAIMER}"
    if not body.startswith(DISCLAIMER):
        body = f"{header}\n\n{body}"
    if not body.endswith(DISCLAIMER):
        body = f"{body}\n\n{footer}"
    return body


def html_with_disclaimer(html: str) -> str:
    """Wrap an HTML body with the disclaimer at the top and bottom. Idempotent."""
    if html.startswith(_HTML_OPEN):
        return html
    box = (
        '<div style="font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:1.4;'
        "background:#fef3c7;border:1px solid #f59e0b;color:#78350f;padding:10px 12px;"
        f'margin:12px 0">{escape(DISCLAIMER)}</div>'
    )
    return f"{_HTML_OPEN}{box}\n{html}\n{box}</div>"
