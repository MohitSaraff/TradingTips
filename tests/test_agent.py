from __future__ import annotations

from datetime import date

import pytest

from tradingtips.agent import CONCEPTS, LLMError, build_digest, concept_of_the_day, get_llm_client
from tradingtips.agent.digest import SYSTEM_PROMPT, build_prompt
from tradingtips.config import Settings
from tradingtips.disclaimer import DISCLAIMER
from tradingtips.screeners import Candidate, ScreenHit

TODAY = date(2025, 1, 31)


class FakeLLM:
    def __init__(self, reply="LLM DIGEST BODY", error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def complete(self, system, user):
        self.calls.append((system, user))
        if self.error:
            raise self.error
        return self.reply


@pytest.fixture
def candidate():
    return Candidate(
        ticker="INFY.NS",
        price=1500.0,
        price_date="2025-01-31",
        hits=[ScreenHit("INFY.NS", "rsi_oversold", 0.5, "RSI(14) is 22.0, below 30 (oversold)")],
        fundamentals={"name": "Infosys Limited", "sector": "Technology", "pe": 24.0, "roe": 0.3},
        news=["Infosys wins large deal"],
    )


def test_concept_rotates_daily():
    first = concept_of_the_day(date(2025, 1, 1))
    assert first in CONCEPTS
    assert concept_of_the_day(date(2025, 1, 2)) != first
    assert concept_of_the_day(date(2025, 1, 1)) == first


def test_prompt_contains_candidate_facts_news_and_concept(candidate):
    prompt = build_prompt([candidate], TODAY)
    assert "INFY.NS" in prompt
    assert "RSI(14) is 22.0" in prompt
    assert "Infosys wins large deal" in prompt
    assert concept_of_the_day(TODAY)[0] in prompt
    assert "Key risks" in prompt
    assert "not financial advice" in prompt
    assert "NOT a financial adviser" in SYSTEM_PROMPT


def test_digest_uses_llm_and_always_adds_disclaimer(candidate):
    llm = FakeLLM()
    digest = build_digest([candidate], llm, TODAY)
    assert "LLM DIGEST BODY" in digest
    assert digest.startswith(DISCLAIMER)
    assert digest.endswith(DISCLAIMER)
    assert len(llm.calls) == 1


@pytest.mark.parametrize("llm", [None, FakeLLM(error=RuntimeError("api down")), FakeLLM(reply=" ")])
def test_digest_falls_back_to_offline_template(candidate, llm):
    digest = build_digest([candidate], llm, TODAY)
    assert "Infosys Limited (INFY.NS)" in digest
    assert "RSI(14) is 22.0" in digest
    assert "Infosys wins large deal" in digest
    assert "Key risks" in digest
    assert "CONCEPT OF THE DAY" in digest
    assert digest.startswith(DISCLAIMER)


def test_digest_with_no_candidates():
    digest = build_digest([], None, TODAY)
    assert "No stocks passed" in digest
    assert "CONCEPT OF THE DAY" in digest
    assert DISCLAIMER in digest


def test_get_llm_client_validation():
    assert get_llm_client(Settings(llm_provider="none")) is None
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        get_llm_client(Settings(llm_provider="anthropic"))
    with pytest.raises(LLMError, match="OPENAI_API_KEY"):
        get_llm_client(Settings(llm_provider="openai"))
    with pytest.raises(LLMError, match="Unknown"):
        get_llm_client(Settings(llm_provider="gemini"))
