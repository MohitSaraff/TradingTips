from __future__ import annotations

import smtplib
from datetime import date

import numpy as np

from tests.test_swing import SETTINGS, breakout_prices, rising_market
from tradingtips.charts import swing_chart
from tradingtips.disclaimer import DISCLAIMER, html_with_disclaimer
from tradingtips.notify import Notifier, RichMessage
from tradingtips.notify.email import EmailNotifier
from tradingtips.notify.html import build_rich_digest, chart_url, text_to_html
from tradingtips.swing import SwingScan, find_setups

BODY = """TODAY'S SUMMARY
One stock passed. Prices <b>moved</b> & settled.

1. Mahindra (M&M.NS)
- Why it passed:
    - Above its 200-day average
- Key risks: demand

BEFORE YOU ACT
Paper-trade first."""


def scan_with_breakout() -> tuple[SwingScan, dict]:
    prices = {"X.NS": breakout_prices()}
    return find_setups(prices, rising_market(266), SETTINGS), prices


def test_text_to_html_formats_headings_bullets_and_chart_links():
    html = text_to_html(BODY, ["M&M.NS", "M.NS"])

    assert "<h2" in html and "TODAY&#x27;S SUMMARY</h2>" in html
    assert text_to_html("CONCEPT OF THE DAY: P/E ratio").startswith("<h2")
    assert text_to_html("SWING SETUPS TO STUDY (practice only)").startswith("<h2")
    assert text_to_html("NSE and BSE are exchanges.").startswith("<p")
    assert "<h3" in html and "1. Mahindra (M&amp;M.NS)" in html
    assert html.count(chart_url("M&M.NS")) == 1 and "M%26M.NS" in html
    assert chart_url("M.NS") not in html
    assert html.count("<li") == 3 and html.count("<ul") == html.count("</ul>") == 1
    # Text from the digest can never inject markup.
    assert "<b>" not in html and "&lt;b&gt;moved&lt;/b&gt; &amp; settled" in html


def test_swing_chart_is_a_png():
    scan, prices = scan_with_breakout()
    png = swing_chart(prices["X.NS"], scan.setups[0])
    assert png.startswith(b"\x89PNG") and len(png) > 5_000


def test_rich_digest_shows_levels_and_chart_for_each_setup():
    scan, _ = scan_with_breakout()
    setup = scan.setups[0]

    rich = build_rich_digest("Title", BODY, ["M&M.NS"], scan, {"X.NS": b"png"})

    assert rich.images == {"chart1@tradingtips": b"png"}
    assert 'src="cid:chart1@tradingtips"' in rich.html
    for value in (setup.close, setup.stop, setup.target, setup.resistance, setup.support):
        assert f"₹{value:,.2f}" in rich.html
    assert chart_url("X.NS") in rich.html
    assert "Reality check" in rich.html and "SWING SETUPS TO STUDY" in rich.html


def test_rich_digest_without_setups_or_charts():
    weak = SwingScan("2026-01-01", False, stocks=3)
    rich = build_rich_digest("Title", BODY, [], weak, {})
    assert rich.images == {} and "No setups are shown" in rich.html
    assert "<img" not in build_rich_digest("Title", BODY, [], scan_with_breakout()[0], {}).html
    assert "SWING" not in build_rich_digest("Title", BODY).html


def test_html_disclaimer_is_idempotent():
    once = html_with_disclaimer("<p>hi</p>")
    assert once.count("NOT FINANCIAL ADVICE") == 2
    assert html_with_disclaimer(once) == once


def test_plain_channels_ignore_the_formatted_version():
    sent = []

    class Plain(Notifier):
        name = "plain"

        @classmethod
        def from_settings(cls, settings):
            return cls()

        def _deliver(self, subject, body):
            sent.append(body)

    Plain().send("s", "hello", RichMessage("<p>hello</p>"))
    assert sent[0].startswith(DISCLAIMER) and "<p>" not in sent[0]


def test_email_sends_html_with_inline_charts_and_plain_fallback(monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def login(self, user, password):
            pass

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    notifier = EmailNotifier("smtp.example.com", 465, "u", "p", "a@example.com", ["b@example.com"])

    notifier.send(
        "Subject",
        "plain digest",
        RichMessage('<img src="cid:chart1@tradingtips">', {"chart1@tradingtips": b"x"}),
    )

    message = sent[0]
    plain = message.get_body(("plain",)).get_content()
    html = message.get_body(("html",)).get_content()
    assert plain.startswith(DISCLAIMER) and "plain digest" in plain
    assert html.count("NOT FINANCIAL ADVICE") == 2 and "cid:chart1@tradingtips" in html
    related = next(p for p in message.walk() if p.get_content_type() == "multipart/related")
    assert related.get_param("type") == "text/html"
    images = [part for part in message.walk() if part.get_content_type() == "image/png"]
    assert [part["Content-ID"] for part in images] == ["<chart1@tradingtips>"]
    assert images[0].get_content() == b"x"


def test_daily_run_sends_the_formatted_digest(monkeypatch, tmp_path):
    from tradingtips import pipeline
    from tradingtips.data import BENCHMARK_TICKER, Cache, MarketData
    from tradingtips.ledger import Ledger

    frames = {"X.NS": breakout_prices(), BENCHMARK_TICKER: rising_market(266)}
    monkeypatch.setattr(
        MarketData,
        "_download",
        lambda self, tickers: {t: frames[t] for t in tickers if t in frames},
    )
    monkeypatch.setattr(MarketData, "get_fundamentals", lambda self, tickers, refresh=False: {})
    monkeypatch.setattr(pipeline, "resolve_universe", lambda name, tickers=None: ["X.NS"])
    headlines = ["X Ltd <b>wins</b> order", "X Ltd results"]
    monkeypatch.setattr(MarketData, "get_news", lambda self, t, limit=5, refresh=False: headlines)
    got = []

    class Rich(Notifier):
        name = "rich"

        @classmethod
        def from_settings(cls, settings):
            return cls()

        def _deliver(self, subject, body):
            raise AssertionError("the formatted version should be used")

        def _deliver_rich(self, subject, body, rich):
            got.append((body, rich))

    config = {"tickers": ["X.NS"], "screeners": [], "swing": {"universes": ["nifty50"]}}
    market = MarketData(Cache(tmp_path / "cache.sqlite"))
    result = pipeline.run_daily(
        market, config, Ledger(tmp_path / "ledger.csv"), None, [Rich()], today=date(2026, 1, 9)
    )

    body, rich = got[0]
    assert body == result.digest
    assert list(rich.images) == ["chart1@tradingtips"] and rich.images[
        "chart1@tradingtips"
    ].startswith(b"\x89PNG")
    assert "TradingTips daily research digest - 09 Jan 2026" in rich.html
    assert rich.html.count("NOT FINANCIAL ADVICE") == 2
    assert result.swing.setups[0].news == headlines
    assert "    - X Ltd <b>wins</b> order" in body
    assert "<li>X Ltd &lt;b&gt;wins&lt;/b&gt; order</li>" in rich.html

    # A chart failure must not stop the email: the plain text still goes out.
    monkeypatch.setattr("tradingtips.charts.swing_chart", lambda *a: 1 / 0)
    assert pipeline.rich_digest(market, [], result.swing, "body", date(2026, 1, 9)) is None
    assert np.isfinite(result.swing.setups[0].target)


def test_chart_link_goes_to_the_exchange_named_in_the_heading():
    html = text_to_html("1. Infosys (INFY.BO)\n\n2. Infosys (INFY)", ["INFY.NS", "INFY.BO"])
    first, second = html.split("2. Infosys")
    assert chart_url("INFY.BO") in first and chart_url("INFY.NS") not in first
    assert chart_url("INFY.NS") in second
