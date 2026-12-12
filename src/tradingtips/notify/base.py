"""Notifier interface and registry.

To add a channel, subclass :class:`Notifier`, decorate it with :func:`register` and import the
module in ``tradingtips/notify/__init__.py``. Then list its name in ``NOTIFY_CHANNELS``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from tradingtips.config import Settings
from tradingtips.disclaimer import with_disclaimer


class NotifyError(RuntimeError):
    """Raised when a channel is misconfigured or delivery fails."""


class Notifier(ABC):
    name: str = ""

    @classmethod
    @abstractmethod
    def from_settings(cls, settings: Settings) -> Notifier:
        """Build the notifier, raising :class:`NotifyError` if required settings are missing."""

    @abstractmethod
    def _deliver(self, subject: str, body: str) -> None:
        """Send ``body`` over the channel."""

    def send(self, subject: str, body: str) -> None:
        """Deliver a message. The disclaimer is enforced here for every channel."""
        self._deliver(subject, with_disclaimer(body))


NOTIFIERS: dict[str, type[Notifier]] = {}


def register(cls: type[Notifier]) -> type[Notifier]:
    NOTIFIERS[cls.name] = cls
    return cls


def get_notifiers(settings: Settings, channels: list[str] | None = None) -> list[Notifier]:
    notifiers = []
    for channel in channels or settings.notify_channels:
        if channel not in NOTIFIERS:
            raise NotifyError(
                f"Unknown notify channel {channel!r}. Available: {', '.join(sorted(NOTIFIERS))}"
            )
        notifiers.append(NOTIFIERS[channel].from_settings(settings))
    return notifiers
