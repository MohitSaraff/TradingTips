from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

import tradingtips
from tests.conftest import make_prices
from tradingtips import cli
from tradingtips.config import Settings, load_dotenv, load_screener_config
from tradingtips.data import BENCHMARK_TICKER, Cache, MarketData
from tradingtips.disclaimer import DISCLAIMER
from tradingtips.ledger import Ledger
from tradingtips.notify.base import Notifier
from tradingtips.pipeline import WEEKDAYS, long_term_day, run_daily, run_report

CONFIG = {
    "universe": "custom",
    "tickers": ["GOOD", "BAD"],
    "top_n": 5,
    "min_screens_passed": 2,
    "screeners": [{"name": "above_sma"}, {"name": "positive_revenue_growth"}],
    "long_term_days": list(WEEKDAYS),
}


class RecordingNotifier(Notifier):
    name = "recording"

    def __init__(self):
        self.messages = []

    @classmethod
    def from_settings(cls, settings):
        return cls()

    def _deliver(self, subject, body):
        self.messages.append((subject, body))


@pytest.fixture
def market(monkeypatch, uptrend, crash):
    """MarketData with Yahoo Finance replaced by canned data."""
    market = MarketData(Cache(":memory:"))
    prices = {
        "GOOD.NS": make_prices(uptrend),
        "BAD.NS": make_prices(crash),
        BENCHMARK_TICKER: make_prices(uptrend * 100),
    }
    fundamentals = {
        "GOOD.NS": {"name": "Good Co", "revenue_growth": 0.2},
        "BAD.NS": {"name": "Bad Co", "revenue_growth": -0.2},
    }
    monkeypatch.setattr(
        market, "_download", lambda tickers: {t: prices[t] for t in tickers if t in prices}
    )
    monkeypatch.setattr(market, "get_fundamentals", lambda t, refresh=False: fundamentals[t])
    monkeypatch.setattr(market, "get_news", lambda t, limit=5, refresh=False: [f"{t} in the news"])
    return market


def test_run_daily_records_and_notifies(market, tmp_path):
    ledger = Ledger(tmp_path / "suggestions.csv")
    notifier = RecordingNotifier()

    result = run_daily(market, CONFIG, ledger, None, [notifier], today=date(2025, 1, 31))

    assert [c.ticker for c in result.candidates] == ["GOOD.NS"]
    assert result.candidates[0].news == ["GOOD.NS in the news"]
    assert result.delivered_to == ["recording"]
    subject, body = notifier.messages[0]
    assert "not financial advice" in subject
    assert "Good Co (GOOD.NS)" in body
    assert body.startswith(DISCLAIMER)

    (recorded,) = ledger.read()
    assert recorded.ticker == "GOOD.NS"
    assert recorded.date == "2025-01-31"
    assert recorded.entry_price == pytest.approx(200.0)
    assert recorded.benchmark_entry == pytest.approx(20000.0)

    report = run_report(market, ledger)
    assert "GOOD.NS" in report
    assert "+0.0%" in report
    assert DISCLAIMER in report


def test_dry_run_sends_nothing_and_leaves_ledger_alone(market, tmp_path):
    ledger = Ledger(tmp_path / "suggestions.csv")
    notifier = RecordingNotifier()

    result = run_daily(market, CONFIG, ledger, None, [notifier], dry_run=True)

    assert DISCLAIMER in result.digest
    assert "GOOD.NS" in result.digest
    assert notifier.messages == []
    assert result.recorded == [] and result.delivered_to == []
    assert not ledger.path.exists()


def test_long_term_ideas_only_on_long_term_days(market, tmp_path):
    ledger = Ledger(tmp_path / "suggestions.csv")
    notifier = RecordingNotifier()
    config = {**CONFIG, "long_term_days": ["Friday"], "swing": {"universes": ["nifty50"]}}

    tuesday = run_daily(market, config, ledger, None, [notifier], today=date(2025, 1, 28))

    assert tuesday.candidates == [] and tuesday.recorded == []
    assert not ledger.path.exists()
    subject, body = notifier.messages[0]
    assert subject.startswith("TradingTips swing setups - 28 Jan 2025")
    assert "TradingTips swing setups - 28 Jan 2025" in body
    assert "SWING SETUPS TO STUDY" in body and "GOOD.NS" not in body
    assert body.startswith(DISCLAIMER)

    friday = run_daily(market, config, ledger, None, [notifier], today=date(2025, 1, 31))

    assert [s.ticker for s in friday.recorded] == ["GOOD.NS"]
    subject, body = notifier.messages[1]
    assert subject.startswith("TradingTips digest - 31 Jan 2025")
    assert "Good Co (GOOD.NS)" in body and "SWING SETUPS TO STUDY" in body


def test_nothing_is_sent_without_swing_setups_or_long_term_ideas(market, tmp_path):
    notifier = RecordingNotifier()
    config = {**CONFIG, "long_term_days": ["Friday"]}
    result = run_daily(
        market, config, Ledger(tmp_path / "l.csv"), None, [notifier], today=date(2025, 1, 28)
    )
    assert notifier.messages == [] and result.delivered_to == []


def test_long_term_days_config():
    monday, friday = date(2025, 1, 27), date(2025, 1, 31)
    assert long_term_day({}, friday) and not long_term_day({}, monday)
    assert long_term_day({"long_term_days": [" monday "]}, monday)
    assert not long_term_day({"long_term_days": []}, friday)
    with pytest.raises(ValueError, match="long_term_days"):
        long_term_day({"long_term_days": ["Fri"]}, friday)


def test_cli_brief_on_a_swing_only_day(market, tmp_path, monkeypatch, capsys):
    config = tmp_path / "screeners.json"
    config.write_text(__import__("json").dumps({**CONFIG, "long_term_days": []}))
    monkeypatch.setenv("TRADINGTIPS_CACHE_DB", str(tmp_path / "cache.sqlite"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "MarketData", lambda cache: market)

    assert cli.main(["brief", "--config", str(config)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("NO LONG-TERM DIGEST TODAY") and "GOOD.NS" not in out


def test_cli_dry_run_prints_digest_without_credentials(market, tmp_path, monkeypatch, capsys):
    config = tmp_path / "screeners.json"
    config.write_text(__import__("json").dumps(CONFIG))
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "TELEGRAM_BOT_TOKEN", "LLM_PROVIDER"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TRADINGTIPS_LEDGER", str(tmp_path / "ledger.csv"))
    monkeypatch.setenv("TRADINGTIPS_CACHE_DB", str(tmp_path / "cache.sqlite"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "MarketData", lambda cache: market)

    assert cli.main(["run", "--dry-run", "--config", str(config)]) == 0

    out = capsys.readouterr().out
    assert out.startswith(DISCLAIMER)
    assert "GOOD.NS" in out
    assert not (tmp_path / "ledger.csv").exists()


def test_cli_real_run_fails_fast_without_credentials(tmp_path, monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "LLM_PROVIDER", "NOTIFY_CHANNELS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["run"]) == 1


def test_load_dotenv_does_not_override_existing(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# comment\nLLM_PROVIDER=openai\nTELEGRAM_CHAT_ID='123'\n")
    monkeypatch.setenv("LLM_PROVIDER", "none")
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    load_dotenv(env)
    settings = Settings.from_env()
    assert settings.llm_provider == "none"
    assert settings.telegram_chat_id == "123"


def test_screener_config_defaults_and_overrides(tmp_path):
    assert load_screener_config(None)["universe"] == "nifty50"
    path = tmp_path / "c.json"
    path.write_text('{"top_n": 3}')
    config = load_screener_config(path)
    assert config["top_n"] == 3 and config["screeners"]


def test_no_broker_or_order_placement_code():
    """Guardrail: this version must not integrate with any broker or place orders."""
    banned = ("kiteconnect", "smartapi", "upstox", "place_order", "placeorder", "fyers", "dhanhq")
    for path in Path(tradingtips.__file__).parent.rglob("*.py"):
        source = path.read_text(encoding="utf-8").lower()
        assert not any(word in source for word in banned), path


def test_missing_explicit_config_is_an_error(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="not found"):
        load_screener_config(tmp_path / "missing.json", required=True)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["run", "--dry-run", "--config", str(tmp_path / "missing.json")]) == 1


def test_ledger_skips_candidate_when_benchmark_has_no_close_that_day(uptrend):
    from tradingtips.pipeline import to_suggestions
    from tradingtips.screeners import Candidate

    candidate = Candidate("A.NS", 200.0, "2025-01-31")
    lagging = make_prices(uptrend, end="2025-01-30")
    assert to_suggestions([candidate], lagging) == []
    assert len(to_suggestions([candidate], make_prices(uptrend))) == 1


def test_cli_brief_then_run_with_a_written_digest(market, tmp_path, monkeypatch, capsys):
    config = tmp_path / "screeners.json"
    config.write_text(__import__("json").dumps(CONFIG))
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NOTIFY_CHANNELS", "console")
    monkeypatch.setenv("TRADINGTIPS_LEDGER", str(tmp_path / "ledger.csv"))
    monkeypatch.setenv("TRADINGTIPS_CACHE_DB", str(tmp_path / "cache.sqlite"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "MarketData", lambda cache: market)

    assert cli.main(["brief", "--config", str(config)]) == 0
    brief = capsys.readouterr().out
    assert "GOOD.NS" in brief and "CONCEPT OF THE DAY" in brief
    assert not (tmp_path / "ledger.csv").exists()

    digest = tmp_path / "digest.txt"
    digest.write_text("GOOD.NS explained by an external writer.")
    assert cli.main(["run", "--config", str(config), "--digest-file", str(digest)]) == 0
    out = capsys.readouterr().out
    assert DISCLAIMER in out and "explained by an external writer" in out
    assert (tmp_path / "ledger.csv").exists()

    # A digest written for a different shortlist is replaced by the offline digest.
    digest.write_text("OTHER.NS explained by an external writer.")
    assert cli.main(["run", "--config", str(config), "--digest-file", str(digest)]) == 0
    out = capsys.readouterr().out
    assert "external writer" not in out and "GOOD.NS" in out

    assert cli.main(["run", "--config", str(config), "--digest-file", str(tmp_path / "no")]) == 1


def test_cli_swing_only_run_needs_no_digest_writer(market, tmp_path, monkeypatch, capsys):
    config = tmp_path / "screeners.json"
    swing = {"universes": ["nifty50"]}
    config.write_text(__import__("json").dumps({**CONFIG, "long_term_days": [], "swing": swing}))
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("NOTIFY_CHANNELS", "console")
    monkeypatch.setenv("TRADINGTIPS_LEDGER", str(tmp_path / "ledger.csv"))
    monkeypatch.setenv("TRADINGTIPS_CACHE_DB", str(tmp_path / "cache.sqlite"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "MarketData", lambda cache: market)

    assert cli.main(["run", "--config", str(config)]) == 0
    out = capsys.readouterr().out
    assert "SWING SETUPS TO STUDY" in out and "GOOD.NS" not in out
    assert not (tmp_path / "ledger.csv").exists()


def test_cli_uses_the_india_date_for_long_term_days(market, tmp_path, monkeypatch, capsys):
    config = tmp_path / "screeners.json"
    config.write_text(__import__("json").dumps({**CONFIG, "long_term_days": ["Friday"]}))
    monkeypatch.setenv("TRADINGTIPS_CACHE_DB", str(tmp_path / "cache.sqlite"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "MarketData", lambda cache: market)
    monkeypatch.setattr(cli, "market_today", lambda: date(2025, 1, 31))

    assert cli.main(["brief", "--config", str(config)]) == 0
    assert "GOOD.NS" in capsys.readouterr().out
