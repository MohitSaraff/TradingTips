"""Runtime configuration: environment variables and the screener config file."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_SCREENER_CONFIG: dict[str, Any] = {
    "universe": "nifty50",
    "tickers": [],
    "top_n": 5,
    "min_screens_passed": 2,
    "long_term_days": ["Friday"],
    "screeners": [
        {"name": "rsi_oversold", "params": {"threshold": 30, "window": 14}},
        {"name": "above_sma", "params": {"window": 200}},
        {"name": "pe_below_sector_median", "params": {}},
        {"name": "positive_revenue_growth", "params": {}},
        {"name": "low_debt", "params": {"max_debt_to_equity": 100}},
    ],
    "swing": {
        "enabled": True,
        "universes": ["nifty50", "midcap150"],
        "top_n": 5,
        "reward_to_risk": 3,
        "max_hold_days": 20,
    },
}


def load_dotenv(path: str | Path = ".env") -> None:
    """Load ``KEY=VALUE`` lines from a .env file without overriding existing variables."""
    env_path = Path(path)
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


@dataclass
class Settings:
    llm_provider: str = "anthropic"
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-5"
    openai_model: str = "gpt-4o-mini"
    notify_channels: list[str] = field(default_factory=lambda: ["telegram"])
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_from: str = ""
    email_to: str = ""
    cache_db: Path = Path(".cache/market_data.sqlite")
    ledger_path: Path = Path("ledger/suggestions.csv")
    config_path: Path = Path("config/screeners.json")

    @classmethod
    def from_env(cls) -> Settings:
        env = os.environ.get
        defaults = cls()
        channels = [c.strip().lower() for c in env("NOTIFY_CHANNELS", "telegram").split(",")]
        return cls(
            llm_provider=(env("LLM_PROVIDER") or defaults.llm_provider).strip().lower(),
            anthropic_api_key=env("ANTHROPIC_API_KEY", ""),
            openai_api_key=env("OPENAI_API_KEY", ""),
            anthropic_model=env("ANTHROPIC_MODEL") or defaults.anthropic_model,
            openai_model=env("OPENAI_MODEL") or defaults.openai_model,
            notify_channels=[c for c in channels if c],
            telegram_bot_token=env("TELEGRAM_BOT_TOKEN", ""),
            telegram_chat_id=env("TELEGRAM_CHAT_ID", ""),
            smtp_host=env("SMTP_HOST") or defaults.smtp_host,
            smtp_port=int(env("SMTP_PORT") or defaults.smtp_port),
            smtp_user=env("SMTP_USER", ""),
            smtp_password=env("SMTP_PASSWORD", ""),
            email_from=env("EMAIL_FROM", ""),
            email_to=env("EMAIL_TO", ""),
            cache_db=Path(env("TRADINGTIPS_CACHE_DB") or defaults.cache_db),
            ledger_path=Path(env("TRADINGTIPS_LEDGER") or defaults.ledger_path),
            config_path=Path(env("TRADINGTIPS_CONFIG") or defaults.config_path),
        )


def load_screener_config(path: str | Path | None, required: bool = False) -> dict[str, Any]:
    """Read the screener config, falling back to the built-in defaults for missing keys.

    With ``required`` a missing file is an error instead of a silent fallback to the defaults.
    """
    config = dict(DEFAULT_SCREENER_CONFIG)
    if required and not (path and Path(path).is_file()):
        raise ValueError(f"Screener config file not found: {path}")
    if path and Path(path).is_file():
        config.update(json.loads(Path(path).read_text(encoding="utf-8")))
    return config
