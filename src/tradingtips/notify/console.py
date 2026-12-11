"""Print the digest to stdout."""

from __future__ import annotations

from tradingtips.config import Settings
from tradingtips.notify.base import Notifier, register


@register
class ConsoleNotifier(Notifier):
    name = "console"

    @classmethod
    def from_settings(cls, settings: Settings) -> ConsoleNotifier:
        return cls()

    def _deliver(self, subject: str, body: str) -> None:
        print(f"{subject}\n\n{body}")
