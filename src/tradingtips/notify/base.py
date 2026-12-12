"""Notifier interface and registry.

To add a channel, subclass :class:`Notifier`, decorate it with :func:`register` and import the
module in ``tradingtips/notify/__init__.py``. Then list its name in ``NOTIFY_CHANNELS``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace

from tradingtips.config import Settings
from tradingtips.disclaimer import html_with_disclaimer, with_disclaimer


class NotifyError(RuntimeError):
    """Raised when a channel is misconfigured or delivery fails."""


@dataclass
class RichMessage:
    """A formatted version of a message, for channels that can show HTML.

    ``images`` maps a content id used in the HTML (``<img src="cid:...">``) to PNG bytes.
    """

    html: str
    images: dict[str, bytes] = field(default_factory=dict)


class Notifier(ABC):
    name: str = ""

    @classmethod
    @abstractmethod
    def from_settings(cls, settings: Settings) -> Notifier:
        """Build the notifier, raising :class:`NotifyError` if required settings are missing."""

    @abstractmethod
    def _deliver(self, subject: str, body: str) -> None:
        """Send ``body`` over the channel."""

    def _deliver_rich(self, subject: str, body: str, rich: RichMessage) -> None:
        """Send the formatted version. Channels that cannot show it send the plain ``body``."""
        self._deliver(subject, body)

    def send(self, subject: str, body: str, rich: RichMessage | None = None) -> None:
        """Deliver a message. The disclaimer is enforced here for every channel."""
        body = with_disclaimer(body)
        if rich is None:
            self._deliver(subject, body)
        else:
            self._deliver_rich(subject, body, replace(rich, html=html_with_disclaimer(rich.html)))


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
