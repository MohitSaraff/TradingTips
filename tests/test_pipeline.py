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
from tradingtips.pipeline import run_daily, run_report

CONFIG = {
    "universe": "custom",
    "tickers": ["GOOD", "BAD"],
    "top_n": 5,
    "min_screens_passed": 2,
    "screeners": [{"name": "above_sma"}, {"name": "positive_revenue_growth"}],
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
