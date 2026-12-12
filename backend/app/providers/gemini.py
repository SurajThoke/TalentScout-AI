"""Gemini Developer API factory and safe synchronous invocation."""

from typing import Any

from langchain_core.runnables import Runnable
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai.chat_models import (
    GoogleAuthenticationError, GooglePermissionDeniedError, GoogleRateLimitError,
    GoogleTimeoutError, GoogleConnectionError, GoogleAPIError,
)

from app.config import Settings
from app.providers.errors import (
    ProviderAuthenticationError, ProviderConfigurationError, ProviderRateLimitError,
    ProviderResponseError, ProviderTimeoutError, ProviderUnavailableError,
)


def create_model(settings: Settings) -> ChatGoogleGenerativeAI:
    """Return a bindable model. The Google SDK counts the initial attempt."""
    key = settings.google_api_key
    if not key or not key.get_secret_value().strip() or not settings.gemini_model:
        raise ProviderConfigurationError("Set GOOGLE_API_KEY and GEMINI_MODEL in backend/.env.")
    try:
        return ChatGoogleGenerativeAI(
            model=settings.gemini_model, api_key=key, vertexai=False,
            temperature=settings.llm_temperature, timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries + 1,
        )
    except Exception:
        raise ProviderConfigurationError("Check Gemini model and client settings.") from None


def invoke(model: Runnable, prompt: str | list) -> tuple[Any, dict | None]:
    """Accept plain, tool-bound or include_raw structured runnables."""
    try:
        result = model.invoke(prompt)
    except (GoogleAuthenticationError, GooglePermissionDeniedError):
        raise ProviderAuthenticationError() from None
    except GoogleRateLimitError:
        raise ProviderRateLimitError() from None
    except (GoogleTimeoutError, TimeoutError):
        raise ProviderTimeoutError() from None
    except (GoogleConnectionError, GoogleAPIError, OSError):
        raise ProviderUnavailableError() from None
    except Exception:
        raise ProviderResponseError("Gemini request failed. Verify model access and input.") from None

    if isinstance(result, dict) and "raw" in result:
        if result.get("parsing_error") or result.get("parsed") is None:
            raise ProviderResponseError()
        return result["parsed"], getattr(result["raw"], "usage_metadata", None)
    return result, getattr(result, "usage_metadata", None)
