"""Deliver the digest by email over SMTP (STARTTLS, or TLS from the start on port 465)."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from tradingtips.config import Settings
from tradingtips.notify.base import Notifier, NotifyError, RichMessage, register

IMPLICIT_TLS_PORT = 465


@register
class EmailNotifier(Notifier):
    name = "email"

    def __init__(
        self, host: str, port: int, user: str, password: str, sender: str, recipients: list[str]
    ) -> None:
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.sender = sender
        self.recipients = recipients

    @classmethod
    def from_settings(cls, settings: Settings) -> EmailNotifier:
        recipients = [addr.strip() for addr in settings.email_to.split(",") if addr.strip()]
        sender = settings.email_from or settings.smtp_user
        if not (settings.smtp_user and settings.smtp_password and sender and recipients):
            raise NotifyError("Email needs SMTP_USER, SMTP_PASSWORD and EMAIL_TO")
        return cls(
            settings.smtp_host,
            settings.smtp_port,
            settings.smtp_user,
            settings.smtp_password,
            sender,
            recipients,
        )

    def _connect(self) -> smtplib.SMTP:
        context = ssl.create_default_context()
        if self.port == IMPLICIT_TLS_PORT:
            return smtplib.SMTP_SSL(self.host, self.port, timeout=30, context=context)
        smtp = smtplib.SMTP(self.host, self.port, timeout=30)
        try:
            smtp.starttls(context=context)
        except BaseException:
            smtp.close()
            raise
        return smtp

    def _deliver(self, subject: str, body: str) -> None:
        self._send(self._message(subject, body))

    def _deliver_rich(self, subject: str, body: str, rich: RichMessage) -> None:
        """Send the HTML version with its charts inline; ``body`` stays as the plain-text part."""
        message = self._message(subject, body)
        message.add_alternative(rich.html, subtype="html")
        html_part = message.get_payload()[-1]
        for content_id, png in rich.images.items():
            html_part.add_related(
                png, maintype="image", subtype="png", cid=f"<{content_id}>", disposition="inline"
            )
        if rich.images:
            html_part.set_param("type", "text/html")
        self._send(message)

    def _message(self, subject: str, body: str) -> EmailMessage:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self.sender
        message["To"] = ", ".join(self.recipients)
        message.set_content(body)
        return message

    def _send(self, message: EmailMessage) -> None:
        try:
            with self._connect() as smtp:
                smtp.login(self.user, self.password)
                smtp.send_message(message)
        except (smtplib.SMTPException, OSError) as exc:
            raise NotifyError(f"Email delivery failed: {exc}") from exc
