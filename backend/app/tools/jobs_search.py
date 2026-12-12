"""A fresh tool closure owns exactly one provider request and its bounded retries."""

import json
import re
from time import perf_counter

from langchain_core.tools import StructuredTool
from pydantic import Field, field_validator

from app.providers.adzuna import AdzunaClient
from app.providers.errors import ProviderError
from app.schemas.common import Country, DomainModel, Label, Positive
from app.services.normalization import normalize

COUNTRIES = frozenset("AT AU BE BR CA CH DE ES FR GB IN IT MX NL NZ PL SG US ZA".split())


def safe_label(value):
    return bool(re.fullmatch(r"[\w .+#,'’()/-]{1,150}", value)
                and "//" not in value and not value.startswith(("/", "-", "."))
                and not re.search(r"\b(?:sudo|curl|wget|powershell|cmd|bash|sh|rm)\b", value, re.I))


class SearchArgs(DomainModel):
    keyword: Label = Field(description="One exact approved title")
    location: Label = Field(description="Exact approved location")
    country_code: Country = Field(description="Approved two-letter market code")
    page: Positive = Field(description="Next consecutive page, starting at 1")
    results_per_page: Positive = Field(le=50, description="Fixed page size from the prompt")
    max_age_days: Positive = Field(le=365, description="Approved posting age in days")

    @field_validator("keyword", "location")
    @classmethod
    def public_label(cls, value):
        if not safe_label(value):
            raise ValueError("Invalid search label")
        return value

    @field_validator("country_code")
    @classmethod
    def supported(cls, value):
        if value not in COUNTRIES:
            raise ValueError("Unsupported country")
        return value


def jobs_tool(cfg, remaining):
    def search_jobs(**kwargs):
        """Fetch one approved Adzuna page. Returns counts and pagination availability."""
        args = SearchArgs(**kwargs)
        start = perf_counter()
        settings = cfg.model_copy(update={"http_max_retries": min(cfg.http_max_retries, remaining - 1)})
        records, warnings = [], []
        returned, total = 0, None
        with AdzunaClient(settings) as client:
            try:
                response = client.search(args.keyword, args.location, args.country_code, args.page,
                                         args.results_per_page, args.max_age_days)
                returned, total = len(response.results), response.count
                if returned > args.results_per_page:
                    outcome = "response"
                    warnings.append("Provider exceeded requested page size.")
                else:
                    records, warnings = normalize(response.results, args.country_code)
                    outcome = "success" if records else "response" if returned else "empty"
            except ProviderError as exc:
                outcome = exc.category
                warnings.append(type(exc).message)
        more = (outcome == "success" and returned == args.results_per_page and
                (total is None or args.page * args.results_per_page < total))
        summary = dict(outcome=outcome, returned=returned, total=total, more=more,
                       normalized=len(records), requests=client.request_count, warnings=warnings,
                       duration=perf_counter() - start)
        return json.dumps(summary), records

    return StructuredTool.from_function(
        search_jobs, args_schema=SearchArgs, response_format="content_and_artifact",
        handle_validation_error=json.dumps({"outcome": "invalid_arguments"}),
    )
