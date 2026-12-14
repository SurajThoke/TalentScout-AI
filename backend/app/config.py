from pathlib import Path

from typing import Literal

from pydantic import AliasChoices, AnyHttpUrl, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.analytics.confidence_policy import DEFAULT, Policy


class Settings(BaseSettings):
    public_demo: bool = False
    max_active_runs: int = Field(2, ge=1, le=32)
    max_retained_runs: int = Field(20, ge=1, le=500)
    max_request_chars: int = Field(4000, ge=1, le=10000)
    max_run_events: int = Field(1000, ge=1, le=10000)
    retention_minutes: int = Field(60, ge=1)
    heartbeat_seconds: float = Field(15, gt=0, le=120)
    provider_concurrency: int = Field(2, ge=1, le=16)
    starts_per_hour: int = Field(20, ge=1, le=1000)
    confidence_policy: Policy = DEFAULT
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
    llm_provider: Literal["gemini", "groq"] = "gemini"
    groq_api_key: SecretStr | None = None
    groq_model: str = Field("openai/gpt-oss-120b", pattern=r"^[a-zA-Z0-9._/-]+$")
    groq_rpm: int = Field(30, ge=1, validation_alias=AliasChoices("GROQ_REQUESTS_PER_MINUTE", "GROQ_RPM"))
    groq_tpm: int = Field(8000, ge=1, validation_alias=AliasChoices("GROQ_TOKENS_PER_MINUTE", "GROQ_TPM"))
    groq_rpd: int = Field(1000, ge=1, validation_alias=AliasChoices("GROQ_REQUESTS_PER_DAY", "GROQ_RPD"))
    groq_tpd: int = Field(200000, ge=1, validation_alias=AliasChoices("GROQ_TOKENS_PER_DAY", "GROQ_TPD"))
    groq_min_interval: float = Field(2, ge=0, allow_inf_nan=False)
    groq_max_output_tokens: int = Field(2000, ge=1)

    @property
    def llm_model(self):
        return self.groq_model if self.llm_provider == "groq" else self.gemini_model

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
    initial_tool_calls: int = Field(8, ge=1, le=50)
    max_tool_calls: int = Field(16, ge=1, le=50)
    max_http_requests: int = Field(24, ge=1, le=300)
    relevance_threshold: int = Field(70, ge=1, le=100)
    borderline_threshold: int = Field(50, ge=0, le=99)
    near_duplicate_threshold: float = Field(.90, gt=0, le=1)
    relevance_weights: dict[str, int] = {
        "title": 40, "location": 25, "seniority": 15, "skills": 15, "work_mode": 5
    }
    max_selection_rounds: int = Field(4, ge=1, le=20)
    max_age_days: int = Field(30, ge=1, le=365)
    max_clarification_rounds: int = Field(2, ge=1, le=5)
    max_search_retries: int = Field(2, ge=0, le=2)
    max_postings_per_run: int = Field(300, ge=1, le=1000)
    months_per_year: int = Field(12, ge=1, le=12)
    weeks_per_year: int = Field(52, ge=1, le=53)
    days_per_year: int = Field(260, ge=1, le=366)
    hours_per_year: int = Field(2080, ge=1, le=8784)
    salary_range_ratio: float = Field(3, gt=1, allow_inf_nan=False)
    salary_iqr_multiplier: float = Field(1.5, gt=0, allow_inf_nan=False)
    salary_iqr_min_sample: int = Field(8, ge=4)
    reports_enabled: bool = False
    report_llm: bool = True
    report_call_budget: int = Field(2, ge=0, le=2)
    report_context_bytes: int = Field(48000, ge=1)
    skills_enabled: bool = False
    enable_parallel_skill_extraction: bool = True
    skill_top_n: int = Field(20, ge=1, le=1000)
    skill_batch_size: int = Field(25, ge=1, le=25)
    skill_workers: int = Field(2, ge=1, le=8,
        validation_alias=AliasChoices("SKILL_MAX_CONCURRENCY", "SKILL_WORKERS"))
    skill_chars: int = Field(6000, ge=1, le=1000000,
        validation_alias=AliasChoices("SKILL_MAX_DESCRIPTION_CHARS", "SKILL_CHARS"))
    skill_input_tokens: int = Field(12000, ge=1, le=1000000,
        validation_alias=AliasChoices("SKILL_MAX_ESTIMATED_INPUT_TOKENS", "SKILL_INPUT_TOKENS"))
    skill_output_tokens: int = Field(8192, ge=1, le=1000000,
        validation_alias=AliasChoices("SKILL_MAX_OUTPUT_TOKENS", "SKILL_OUTPUT_TOKENS"))
    skill_attempts: int = Field(2, ge=1, le=2,
        validation_alias=AliasChoices("SKILL_MAX_BATCH_ATTEMPTS", "SKILL_ATTEMPTS"))
    skill_calls: int = Field(24, ge=0, le=1000,
        validation_alias=AliasChoices("SKILL_MAX_TOTAL_LLM_CALLS", "SKILL_CALLS"))
    skill_rpm: int = Field(0, ge=0, le=1000000)
    skill_tpm: int = Field(0, ge=0, le=1000000)
    batch_size: int = Field(5, ge=1, le=50)
    request_timeout: float = Field(15, ge=1, le=120)
    http_max_retries: int = Field(2, ge=0, le=5)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @model_validator(mode="after")
    def consistent(self):
        if self.public_demo:
            self.google_api_key = self.groq_api_key = None
            self.adzuna_app_id = self.adzuna_app_key = None
            self.llm_provider = "gemini"
            self.gemini_model = "synthetic"
            self.report_llm = False
            self.require_plan_approval = True
            self.target_postings = self.results_per_page = 6
            self.min_relevant_postings = 3
        if self.llm_provider == "groq":
            # Plan batches against the same ceilings enforced by the client.
            self.skill_output_tokens = min(self.skill_output_tokens, self.groq_max_output_tokens)
            self.skill_input_tokens = min(self.skill_input_tokens,
                                          max(1, self.groq_tpm - self.skill_output_tokens))
        if not self.enable_parallel_skill_extraction:
            self.skill_workers = 1
        if self.borderline_threshold >= self.relevance_threshold:
            raise ValueError("Borderline must be below acceptance")
        if (set(self.relevance_weights) != {"title", "location", "seniority", "skills", "work_mode"}
                or min(self.relevance_weights.values()) <= 0):
            raise ValueError("Supply all five positive relevance weights")
        if self.min_relevant_postings > self.target_postings:
            raise ValueError("Minimum exceeds target")
        self.initial_tool_calls = min(self.initial_tool_calls, self.max_tool_calls, self.max_http_requests)
        self.target_postings = min(self.target_postings, self.max_postings_per_run)
        self.min_relevant_postings = min(self.min_relevant_postings, self.target_postings)
        return self
