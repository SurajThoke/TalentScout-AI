"""Synchronous model selection and process-wide Groq request accounting."""
import json
from collections import deque
from functools import lru_cache
from threading import Lock
from time import monotonic, sleep

import groq
import tiktoken
from langchain_groq import ChatGroq
from pydantic import PrivateAttr

from app.observability.runtime import Stopped, checkpoint, provider_slot
from app.providers import errors, gemini


class Budget:
    def __init__(self, rpm, tpm, rpd, tpd, interval):
        self.rpm, self.tpm = rpm, tpm
        self.rpd, self.tpd = rpd, tpd
        self.interval = max(interval, 60 / rpm)
        self.lock = Lock()
        self.history = deque()
        self.next_start = 0
        self.blocked_until = 0

    def throttle(self, retry_after):
        try:
            delay = float(retry_after)
        except (TypeError, ValueError):
            delay = 60
        with self.lock:
            self.blocked_until = max(self.blocked_until, monotonic() + max(1, delay))

    def reserve(self, tokens):
        if tokens > min(self.tpm, self.tpd):
            raise errors.ProviderConfigurationError("Request exceeds Groq token budget.")
        while True:
            runtime = checkpoint()
            with self.lock:
                now = monotonic()
                if now < self.blocked_until:
                    raise errors.ProviderRateLimitError()
                while self.history and self.history[0][0] <= now - 86400:
                    self.history.popleft()
                if len(self.history) >= self.rpd or sum(r[1] for r in self.history) + tokens > self.tpd:
                    raise errors.ProviderRateLimitError()
                delay = self.next_start - now
                count, total = 0, tokens
                for stamp, cost in reversed(self.history):
                    if stamp <= now - 60:
                        break
                    count += 1
                    total += cost
                    if count >= self.rpm or total > self.tpm:
                        delay = max(delay, stamp + 60 - now)
                        break
                if delay <= 0:
                    entry = [now, tokens]
                    self.history.append(entry)
                    self.next_start = now + self.interval
                    return entry
            if runtime:
                runtime.stop.wait(delay)
            else:
                sleep(delay)


shared_budget = lru_cache(maxsize=32)(Budget)


@lru_cache(maxsize=1)
def encoding():
    try:
        return tiktoken.get_encoding("o200k_base")
    except Exception:
        # Cold cache without network access. UTF-8 bytes give a conservative bound.
        return None


class PacedGroq(ChatGroq):
    _budget: Budget = PrivateAttr()
    _input_limit: int = PrivateAttr()

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        # Include the actual bound tool definitions and JSON schema in the estimate.
        rows, params = self._create_message_dicts(messages, stop)
        body = json.dumps({**params, **kwargs, "messages": rows}, ensure_ascii=False, default=str)
        tokenizer = encoding()
        size = len(tokenizer.encode_ordinary(body)) if tokenizer else len(body.encode())
        size += 128 + 8 * len(rows)
        if size > self._input_limit:
            raise errors.ProviderConfigurationError("Groq prompt exceeds input budget.")
        entry = self._budget.reserve(size + self.max_tokens)
        try:
            result = super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        except groq.RateLimitError as exc:
            # A different process may already have consumed the account quota.
            self._budget.throttle(exc.response.headers.get("retry-after"))
            raise
        actual = (result.llm_output or {}).get("token_usage", {}).get("total_tokens")
        if isinstance(actual, int) and actual > 0:
            with self._budget.lock:
                entry[1] = actual
        return result


def create_model(settings, *, output_tokens=None):
    if settings.public_demo:
        from app.providers.synthetic import SyntheticModel
        return SyntheticModel()
    if settings.llm_provider == "gemini":
        if output_tokens is None:
            return gemini.create_model(settings)
        return gemini.create_model(settings, output_tokens=output_tokens)
    runtime = checkpoint()
    key = settings.groq_api_key
    if not key or not key.get_secret_value().strip():
        raise errors.ProviderConfigurationError("Set GROQ_API_KEY in backend/.env.")
    try:
        model = PacedGroq(
            model=settings.groq_model, api_key=key, temperature=settings.llm_temperature,
            timeout=settings.llm_timeout, max_retries=0,
            max_tokens=min(output_tokens or settings.groq_max_output_tokens,
                           settings.groq_max_output_tokens),
            reasoning_effort="low" if settings.groq_model.startswith("openai/gpt-oss-") else None,
        )
        model._budget = shared_budget(settings.groq_rpm, settings.groq_tpm, settings.groq_rpd,
                                      settings.groq_tpd, settings.groq_min_interval)
        model._input_limit = settings.skill_input_tokens if output_tokens else settings.groq_tpm
        if runtime:
            runtime.clients.append(model.client._client)
        return model
    except Exception:
        raise errors.ProviderConfigurationError("Check Groq model and client settings.") from None


def invoke(settings, model, prompt):
    if settings.llm_provider == "gemini":
        return gemini.invoke(model, prompt)
    try:
        with provider_slot():
            return gemini.unpack(model.invoke(prompt))
    except (errors.ProviderError, Stopped):
        raise
    except (groq.AuthenticationError, groq.PermissionDeniedError):
        raise errors.ProviderAuthenticationError() from None
    except groq.RateLimitError:
        raise errors.ProviderRateLimitError() from None
    except (groq.APITimeoutError, TimeoutError):
        raise errors.ProviderTimeoutError() from None
    except (groq.APIConnectionError, groq.InternalServerError):
        raise errors.ProviderUnavailableError() from None
    except Exception:
        raise errors.ProviderResponseError("Groq request failed. Check model and input.") from None
