"""Offline tests. All requests use synthetic credentials and local transports."""

import logging
from unittest.mock import Mock, patch

import httpx
import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from app.config import Settings
from app.providers import errors, gemini
from app.providers.adzuna import AdzunaClient
from scripts.check_apis import check_tool


@pytest.fixture
def cfg(monkeypatch):
    for key in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "ADZUNA_APP_ID", "ADZUNA_APP_KEY"):
        monkeypatch.delenv(key, raising=False)
    return Settings(_env_file=None, google_api_key="private-token", gemini_model="demo",
                    adzuna_app_id="private-id", adzuna_app_key="private-key",
                    http_max_retries=2, llm_max_retries=1)


def test_missing(cfg):
    cfg.google_api_key = cfg.adzuna_app_id = None
    with pytest.raises(errors.ProviderConfigurationError, match="GOOGLE_API_KEY"):
        gemini.create_model(cfg)
    with AdzunaClient(cfg, transport=httpx.MockTransport(Mock())) as client:
        with pytest.raises(errors.ProviderConfigurationError, match="ADZUNA_APP_ID"):
            client.search("test", "test")


def test_model(cfg):
    with patch.object(gemini, "ChatGoogleGenerativeAI") as factory:
        assert gemini.create_model(cfg) is factory.return_value
        assert factory.call_args.kwargs == dict(
            model="demo", api_key=cfg.google_api_key, temperature=cfg.llm_temperature,
            timeout=cfg.llm_timeout, max_retries=2, vertexai=False,
        )
    model = Mock()
    model.invoke.return_value = AIMessage(content="ok")
    assert gemini.invoke(model, "test")[1] is None
    model.invoke.side_effect = RuntimeError("private-token")
    with pytest.raises(errors.ProviderResponseError) as caught:
        gemini.invoke(model, "test")
    assert "private" not in str(caught.value) + repr(cfg)


def test_tool():
    with pytest.raises(errors.ProviderResponseError):
        check_tool(AIMessage(content="42"))
    check_tool(AIMessage(content="", tool_calls=[
        {"id": "call", "name": "add", "args": {"a": 17, "b": 25}}
    ]))


@pytest.mark.parametrize("jobs", [[], [{"id": "sample", "extra": 1}]])
def test_success(cfg, jobs, caplog):
    def respond(request):
        assert request.url.path == "/v1/api/jobs/us/search/2"
        assert request.url.params["max_days_old"] == "7"
        return httpx.Response(200, json={"results": jobs, "count": len(jobs)})

    caplog.set_level(logging.DEBUG)
    with AdzunaClient(cfg, transport=httpx.MockTransport(respond)) as client:
        result = client.search("test", "test", "US", page=2, max_days_old=7)
    assert result.results == jobs and result.count == len(jobs)
    assert "private" not in caplog.text


@pytest.mark.parametrize("status,expected,attempts", [
    (401, errors.ProviderAuthenticationError, 1),
    (403, errors.ProviderAuthenticationError, 1),
    (404, errors.ProviderConfigurationError, 1),
    (429, errors.ProviderRateLimitError, 3),
    (500, errors.ProviderUnavailableError, 3),
    (200, errors.ProviderResponseError, 1),
    (None, errors.ProviderTimeoutError, 3),
])
def test_failure(cfg, status, expected, attempts, caplog):
    def respond(request):
        if status is None:
            raise httpx.ReadTimeout(str(request.url))
        return httpx.Response(status, content=b"private-key", headers={"Retry-After": "999"})

    handler = Mock(side_effect=respond)
    with patch("app.providers.adzuna.time.sleep") as sleep:
        with AdzunaClient(cfg, transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(expected) as caught:
                client.search("test", "test")
        assert handler.call_count == attempts and sleep.call_count == attempts - 1
        if status == 429:
            sleep.assert_called_with(10)
    assert "private" not in str(caught.value) + caplog.text


def test_invalid_settings():
    with pytest.raises(ValidationError) as caught:
        Settings(_env_file=None, llm_max_retries=-1, adzuna_base_url="https://private-host")
    assert "private-host" not in str(caught.value)


def test_recovery(cfg):
    handler = Mock(side_effect=[
        httpx.ConnectError("private-key"), httpx.Response(200, json={"results": []})
    ])
    with patch("app.providers.adzuna.time.sleep") as sleep:
        with AdzunaClient(cfg, transport=httpx.MockTransport(handler)) as client:
            assert client.search("test", "test").results == []
        sleep.assert_called_once_with(1)


@pytest.mark.parametrize("body", [{}, {"results": [None]}, {"results": [], "count": -1}])
def test_invalid_envelope(cfg, body):
    handler = Mock(return_value=httpx.Response(200, json=body))
    with AdzunaClient(cfg, transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(errors.ProviderResponseError):
            client.search("test", "test")
    handler.assert_called_once()
