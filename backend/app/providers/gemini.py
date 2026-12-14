"""Gemini Developer API factory and safe synchronous invocation."""

from typing import Any

from langchain_core.runnables import Runnable
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai.chat_models import (
    GoogleAuthenticationError, GooglePermissionDeniedError, GoogleRateLimitError,
    GoogleTimeoutError, GoogleConnectionError, GoogleAPIError,
)

from app.config import Settings
from app.observability.runtime import checkpoint, provider_slot
from app.providers.errors import (
    ProviderError, ProviderAuthenticationError, ProviderConfigurationError, ProviderRateLimitError,
    ProviderResponseError, ProviderTimeoutError, ProviderUnavailableError,
)


def create_model(settings: Settings, *, output_tokens: int | None = None) -> ChatGoogleGenerativeAI:
    """Return a bindable model. The Google SDK counts the initial attempt."""
    runtime = checkpoint()
    key = settings.google_api_key
    if not key or not key.get_secret_value().strip() or not settings.gemini_model:
        raise ProviderConfigurationError("Set GOOGLE_API_KEY and GEMINI_MODEL in backend/.env.")
    try:
        model = ChatGoogleGenerativeAI(
            model=settings.gemini_model, api_key=key, vertexai=False,
            temperature=settings.llm_temperature, timeout=settings.llm_timeout,
            **({"max_output_tokens": output_tokens} if output_tokens else {}),
            max_retries=settings.llm_max_retries + 1,
        )
        if runtime:
            runtime.clients.append(model.client)
        return model
    except Exception:
        raise ProviderConfigurationError("Check Gemini model and client settings.") from None


def invoke(model: Runnable, prompt: str | list) -> tuple[Any, dict | None]:
    """Accept plain, tool-bound or include_raw structured runnables."""
    try:
        with provider_slot():
            result = model.invoke(prompt)
    except ProviderError:
        raise
    except (GoogleAuthenticationError, GooglePermissionDeniedError):
        raise ProviderAuthenticationError() from None
    except GoogleRateLimitError:
        raise ProviderRateLimitError() from None
    except (GoogleTimeoutError, TimeoutError):
        raise ProviderTimeoutError() from None
    except (GoogleConnectionError, GoogleAPIError, OSError) as exc:
        if any(word in str(exc).lower() for word in ("api_key_invalid", "api key not valid")):
            raise ProviderAuthenticationError() from None
        if any(word in str(exc).lower() for word in ("context length", "token limit", "too many tokens")):
            raise ProviderResponseError() from None
        raise ProviderUnavailableError() from None
    except Exception:
        raise ProviderResponseError("Gemini request failed. Verify model access and input.") from None

    return unpack(result)


def unpack(result):
    if isinstance(result, dict) and "raw" in result:
        metadata = getattr(result["raw"], "response_metadata", None) or {}
        if str(metadata.get("finish_reason", "")).upper().endswith(("MAX_TOKENS", "LENGTH")):
            result = {**result, "parsed": None}
        if result.get("parsing_error") or result.get("parsed") is None:
            error = ProviderResponseError()
            usage = getattr(result["raw"], "usage_metadata", None) or {}
            error.tokens = {k: usage[k] for k in ("input_tokens", "output_tokens", "total_tokens")
                            if isinstance(usage.get(k), int) and usage[k] >= 0}
            raise error
        return result["parsed"], getattr(result["raw"], "usage_metadata", None)
    return result, getattr(result, "usage_metadata", None)
