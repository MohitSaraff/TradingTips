"""The hard-coded disclaimer attached to every user-facing output."""

from __future__ import annotations

DISCLAIMER = (
    "⚠️ NOT FINANCIAL ADVICE. This is an automated, educational research digest. "
    "It is not a recommendation to buy or sell any security. Screens can be wrong, data can be "
    "stale or inaccurate, and you can lose money in the stock market. Do your own research and "
    "consider consulting a SEBI-registered investment adviser before investing."
)

_RULE = "=" * 60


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
