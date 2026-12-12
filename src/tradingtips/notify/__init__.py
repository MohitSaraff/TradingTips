"""Pluggable delivery channels for the digest."""

from tradingtips.notify import console, email, telegram  # noqa: F401  (registers channels)
from tradingtips.notify.base import (
    NOTIFIERS,
    Notifier,
    NotifyError,
    RichMessage,
    get_notifiers,
    register,
)

__all__ = ["NOTIFIERS", "Notifier", "NotifyError", "RichMessage", "get_notifiers", "register"]
