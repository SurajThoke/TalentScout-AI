from pathlib import Path

from typing import Literal

from pydantic import AliasChoices, AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        hide_input_in_errors=True,
        populate_by_name=True,
        env_ignore_empty=True,
        extra="ignore",
    )

    allowed_origins: list[AnyHttpUrl] = [
        AnyHttpUrl("http://localhost:5173"),
        AnyHttpUrl("http://127.0.0.1:5173"),
    ]
    google_api_key: SecretStr | None = Field(
        None, validation_alias=AliasChoices("GOOGLE_API_KEY", "GEMINI_API_KEY")
    )
    gemini_model: str | None = Field(None, pattern=r"^(models/)?[a-zA-Z0-9._-]+$")
    llm_temperature: float = Field(0, ge=0, le=2)
    llm_timeout: float = Field(30, ge=1, le=180)
    llm_max_retries: int = Field(1, ge=0, le=5)
    adzuna_app_id: SecretStr | None = None
    adzuna_app_key: SecretStr | None = None
    adzuna_base_url: str = Field(
        "https://api.adzuna.com/v1/api", pattern=r"^https://api\.adzuna\.com/v1/api/?$"
    )
    default_country: str = Field("in", pattern="^[a-zA-Z]{2}$")
    target_postings: int = Field(100, ge=1, le=1000)
    min_relevant_postings: int = Field(50, ge=1, le=1000)
    require_plan_approval: bool = True
    results_per_page: int = Field(25, ge=1, le=50)
    max_tool_calls: int = Field(8, ge=1, le=50)
    max_http_requests: int = Field(12, ge=1, le=300)
    max_selection_rounds: int = Field(4, ge=1, le=20)
    max_age_days: int = Field(30, ge=1, le=365)
    max_clarification_rounds: int = Field(2, ge=1, le=5)
    max_search_retries: int = Field(2, ge=0, le=5)
    max_postings_per_run: int = Field(300, ge=1, le=1000)
    batch_size: int = Field(5, ge=1, le=50)
    request_timeout: float = Field(15, ge=1, le=120)
    http_max_retries: int = Field(2, ge=0, le=5)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
