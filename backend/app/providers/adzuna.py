"""Bounded, synchronous Adzuna search. Use as a context manager."""

import logging
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.config import Settings
from app.observability.runtime import checkpoint, provider_slot
from app.providers.errors import (
    ProviderAuthenticationError, ProviderConfigurationError, ProviderRateLimitError,
    ProviderResponseError, ProviderTimeoutError, ProviderUnavailableError,
)


def _exclude_authenticated(record: logging.LogRecord) -> bool:
    # HTTPX logs the full request URL at INFO.
    return "app_key=" not in record.getMessage().lower()


logging.getLogger("httpx").addFilter(_exclude_authenticated)


class SearchResult(BaseModel):
    """Validate the envelope while retaining the original posting dictionaries."""

    model_config = ConfigDict(strict=True, hide_input_in_errors=True)
    results: list[dict[str, Any]]
    count: int | None = Field(None, ge=0)


def _delay(header: str | None, attempt: int) -> float:
    """Honor delta seconds or HTTP dates up to ten seconds."""
    if header:
        try:
            seconds = float(header) if header.isdigit() else (
                parsedate_to_datetime(header) - datetime.now(timezone.utc)
            ).total_seconds()
            return max(0, min(10, seconds))
        except (ValueError, TypeError, OverflowError):
            pass
    return min(10, 2 ** attempt)


class AdzunaClient:
    def __init__(self, settings: Settings, *, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self.request_count = 0
        self.client = httpx.Client(timeout=settings.request_timeout, transport=transport)

    def __enter__(self) -> "AdzunaClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.client.close()

    def search(self, keyword: str, location: str, country: str | None = None,
               page: int = 1, results_per_page: int = 5,
               max_days_old: int | None = None) -> SearchResult:
        """Fetch one page. An empty results list is a successful search."""
        cfg = self.settings
        if cfg.public_demo:
            from app.providers.synthetic import jobs
            self.request_count += 1
            return SearchResult.model_validate(jobs(page))
        if not all(x and x.get_secret_value().strip() for x in
                   (cfg.adzuna_app_id, cfg.adzuna_app_key)):
            raise ProviderConfigurationError("Set ADZUNA_APP_ID and ADZUNA_APP_KEY in backend/.env.")
        code = cfg.default_country if country is None else country
        if not re.fullmatch("[a-zA-Z]{2}", code):
            raise ProviderConfigurationError("Supply a two-letter Adzuna country code.")
        if page < 1 or not 1 <= results_per_page <= 50 or (
            max_days_old is not None and max_days_old < 1
        ):
            raise ProviderConfigurationError("Check page, page size (1-50) and posting age.")
        url = f"{cfg.adzuna_base_url.rstrip('/')}/jobs/{code.lower()}/search/{page}"
        params = {
            "app_id": cfg.adzuna_app_id.get_secret_value(),
            "app_key": cfg.adzuna_app_key.get_secret_value(),
            "what": keyword, "where": location, "results_per_page": results_per_page,
            "content-type": "application/json",
        }
        if max_days_old is not None:
            params["max_days_old"] = max_days_old

        for attempt in range(cfg.http_max_retries + 1):
            retry_after = None
            try:
                self.request_count += 1
                with provider_slot():
                    response = self.client.get(url, params=params)
            except httpx.TimeoutException:
                error = ProviderTimeoutError()
            except httpx.TransportError:
                error = ProviderUnavailableError()
            except httpx.HTTPError:
                raise ProviderResponseError() from None
            else:
                status = response.status_code
                if response.is_success:
                    try:
                        data = response.json()
                        if isinstance(data, dict) and isinstance(data.get("results"), list):
                            rows = data["results"]
                            if any(isinstance(r, dict) for r in rows):
                                data["results"] = [r if isinstance(r, dict) else {} for r in rows]
                        return SearchResult.model_validate(data)
                    except ValueError:
                        raise ProviderResponseError() from None
                if status in (401, 403):
                    raise ProviderAuthenticationError()
                if status in (400, 404, 422):
                    raise ProviderConfigurationError(
                        f"HTTP {status}. Verify country support and search parameters."
                    )
                if status == 429:
                    error = ProviderRateLimitError()
                elif status == 408:
                    error = ProviderTimeoutError()
                elif status in (500, 502, 503, 504):
                    error = ProviderUnavailableError()
                else:
                    raise ProviderResponseError(f"Unexpected HTTP status {status}.")
                retry_after = response.headers.get("Retry-After")
            if attempt == cfg.http_max_retries:
                raise error
            delay = _delay(retry_after, attempt)
            if runtime := checkpoint():
                runtime.stop.wait(delay)
            else:
                time.sleep(delay)
        raise ProviderUnavailableError()
