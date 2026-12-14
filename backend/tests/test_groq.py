from unittest.mock import Mock, patch

import pytest
from langchain_core.messages import AIMessage

from app.analytics.batch_planner import clean
from app.config import Settings
from app.providers import errors, llm
from app.services.report_context import public


def config(**options):
    return Settings(_env_file=None, llm_provider="groq", groq_api_key="local-test", **options)


def test_groq_selection_and_defaults():
    cfg = config()
    assert cfg.llm_model == "openai/gpt-oss-120b"
    model = llm.create_model(cfg)
    assert model.max_retries == 0
    assert model.max_tokens == cfg.skill_output_tokens == 2000
    assert cfg.skill_input_tokens + model.max_tokens <= cfg.groq_tpm
    assert model._budget is llm.create_model(cfg)._budget
    assert Settings(_env_file=None).llm_provider == "gemini"
    with pytest.raises(errors.ProviderConfigurationError):
        llm.create_model(cfg.model_copy(update={"groq_api_key": None}))


def test_budget_pacing_and_daily_cap(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(llm, "monotonic", lambda: now[0])
    monkeypatch.setattr(llm, "sleep", lambda delay: now.__setitem__(0, now[0] + delay))
    budget = llm.Budget(30, 8000, 3, 200000, 3)
    assert budget.reserve(4000)[0] == 0
    assert budget.reserve(4000)[0] == 3
    assert budget.reserve(2000)[0] == 60
    with pytest.raises(errors.ProviderRateLimitError):
        budget.reserve(100)
    now[0] = 86401
    assert budget.reserve(100)[0] == now[0]


def test_large_bound_request_never_sent():
    cfg = config(groq_tpm=2500)
    model = llm.create_model(cfg)
    with patch.object(llm, "encoding", return_value=None), patch.object(model.client, "create") as send:
        with pytest.raises(errors.ProviderConfigurationError):
            llm.invoke(cfg, model.bind(tools=[{"description": "x" * 3000}]), "hello")
        send.assert_not_called()


def test_shared_cooldown(monkeypatch):
    budget = llm.Budget(30, 8000, 1000, 200000, 2)
    monkeypatch.setattr(llm, "monotonic", lambda: 100)
    budget.throttle("12.5")
    with pytest.raises(errors.ProviderRateLimitError):
        budget.reserve(1000)
    monkeypatch.setattr(llm, "monotonic", lambda: 113)
    assert budget.reserve(1000)[1] == 1000


def test_safe_failures_and_truncation():
    cfg = config()
    with pytest.raises(errors.ProviderResponseError) as exc:
        llm.invoke(cfg, Mock(invoke=Mock(side_effect=ValueError("local-test"))), "hello")
    assert "local-test" not in str(exc.value)
    raw = AIMessage(content="", response_metadata={"finish_reason": "length"})
    with pytest.raises(errors.ProviderResponseError):
        llm.invoke(cfg, Mock(invoke=Mock(return_value={"parsed": {}, "raw": raw})), "hello")
    assert public("local-test", cfg) == "[redacted]"
    assert clean("gsk_" + "x" * 30) == "[redacted]"
