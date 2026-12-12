from __future__ import annotations

import ssl

import pytest

from tradingtips.config import Settings
from tradingtips.disclaimer import DISCLAIMER, with_disclaimer
from tradingtips.notify import NOTIFIERS, NotifyError, get_notifiers
from tradingtips.notify import email as email_module
from tradingtips.notify import telegram as telegram_module
from tradingtips.notify.telegram import TelegramNotifier, split_message


def test_with_disclaimer_is_idempotent():
    once = with_disclaimer("hello")
    assert once.startswith(DISCLAIMER) and once.endswith(DISCLAIMER)
    assert with_disclaimer(once) == once


def test_split_message_respects_limit_and_keeps_content():
    text = "\n".join(f"line {i} " + "x" * 50 for i in range(200)) + "\n" + "y" * 9000
    chunks = split_message(text, limit=4096)
    assert all(0 < len(chunk) <= 4096 for chunk in chunks)
    assert "".join(chunks).replace("\n", "") == text.replace("\n", "")


def test_channels_are_pluggable():
    assert {"telegram", "email", "console"} <= set(NOTIFIERS)
    with pytest.raises(NotifyError, match="Unknown notify channel"):
        get_notifiers(Settings(notify_channels=["pigeon"]))


def test_missing_credentials_are_reported():
    with pytest.raises(NotifyError, match="TELEGRAM_BOT_TOKEN"):
        get_notifiers(Settings(notify_channels=["telegram"]))
    with pytest.raises(NotifyError, match="SMTP_USER"):
        get_notifiers(Settings(notify_channels=["email"]))


class FakeResponse:
    def __init__(self, ok=True):
        self.ok = ok
        self.status_code = 200 if ok else 401
        self.text = "Unauthorized"


def test_telegram_sends_chunks_with_disclaimer(monkeypatch):
    sent = []

    def fake_post(url, json, timeout):
        sent.append((url, json))
        return FakeResponse()

    monkeypatch.setattr(telegram_module.requests, "post", fake_post)
    TelegramNotifier("TOKEN", "42").send("subject", "word " * 2000)

    assert len(sent) > 1
    assert all(url == "https://api.telegram.org/botTOKEN/sendMessage" for url, _ in sent)
    assert all(payload["chat_id"] == "42" for _, payload in sent)
    assert sent[0][1]["text"].startswith(DISCLAIMER)
    assert sent[-1][1]["text"].endswith(DISCLAIMER)


def test_telegram_errors_do_not_leak_token(monkeypatch):
    monkeypatch.setattr(telegram_module.requests, "post", lambda *a, **k: FakeResponse(ok=False))
    with pytest.raises(NotifyError) as excinfo:
        TelegramNotifier("SECRET-TOKEN", "42").send("subject", "body")
    assert "401" in str(excinfo.value)
    assert "SECRET-TOKEN" not in str(excinfo.value)


def test_email_sends_message_with_disclaimer(monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            self.host = host

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def starttls(self, context=None):
            sent.append(("tls_verified", context.verify_mode == ssl.CERT_REQUIRED))

        def login(self, user, password):
            sent.append(("login", user))

        def send_message(self, message):
            sent.append(("message", message))

    monkeypatch.setattr(email_module.smtplib, "SMTP", FakeSMTP)
    settings = Settings(
        notify_channels=["email"],
        smtp_user="me@x.com",
        smtp_password="pw",
        email_to="a@x.com,b@x.com",
    )
    get_notifiers(settings)[0].send("Daily digest", "body")

    message = sent[-1][1]
    assert sent[:2] == [("tls_verified", True), ("login", "me@x.com")]
    assert message["To"] == "a@x.com, b@x.com"
    assert message["From"] == "me@x.com"
    assert DISCLAIMER in message.get_content()


def test_email_uses_tls_from_the_start_on_port_465(monkeypatch):
    calls = []

    class FakeSMTPSSL:
        def __init__(self, host, port, timeout, context):
            calls.append(("connect", port, context.verify_mode == ssl.CERT_REQUIRED))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def starttls(self, context=None):
            calls.append(("starttls",))

        def login(self, user, password):
            calls.append(("login", user))

        def send_message(self, message):
            calls.append(("message",))

    monkeypatch.setattr(email_module.smtplib, "SMTP_SSL", FakeSMTPSSL)
    monkeypatch.setattr(email_module.smtplib, "SMTP", None)
    settings = Settings(
        notify_channels=["email"],
        smtp_port=465,
        smtp_user="me@x.com",
        smtp_password="pw",
        email_to="a@x.com",
    )
    get_notifiers(settings)[0].send("Daily digest", "body")

    assert calls == [("connect", 465, True), ("login", "me@x.com"), ("message",)]
