import math
from typing import Annotated, Literal
from pydantic import AfterValidator

from pydantic import AwareDatetime, Field, TypeAdapter, ValidationError, model_validator

from .common import (
    Amount, Country, Currency, DomainModel, Label, Percentage, vacancy_url,
    SalaryPeriod, SalarySource, SeniorityLevel, Text, WorkMode,
)


_SALARY_FIELDS = {
    "minimum": TypeAdapter(Amount), "maximum": TypeAdapter(Amount),
    "currency": TypeAdapter(Currency), "period": TypeAdapter(SalaryPeriod),
    "source": TypeAdapter(SalarySource), "provider_estimate": TypeAdapter(bool),
    "excerpt": TypeAdapter(Text),
}


def _salary_scalar(value) -> str:
    if not isinstance(value, (str, float, int)):
        return "[invalid type]"
    raw = str(value)
    if any(token in raw.lower() for token in ("://", "key=", "token=", "bearer ")):
        return "[redacted]"
    return raw[:120]


class SalaryRecord(DomainModel):
    minimum: Amount | None = None
    maximum: Amount | None = None
    currency: Currency | None = None
    period: SalaryPeriod | None = None
    source: SalarySource = SalarySource.UNKNOWN
    excerpt: Text | None = None
    provider_estimate: bool | None = None
    malformed: dict[Literal["minimum", "maximum", "currency", "period", "source",
                            "provider_estimate", "excerpt", "record"], str] = Field(
        default_factory=dict, description="Unusable salary scalars retained for exclusion review"
    )

    @model_validator(mode="before")
    @classmethod
    def isolate_bad_values(cls, data):
        if isinstance(data, cls):
            return data
        if not isinstance(data, dict):
            return {"malformed": {"record": _salary_scalar(data)}}
        clean = data.copy()
        for key, adapter in _SALARY_FIELDS.items():
            if clean.get(key) is None:
                clean.pop(key, None)
                continue
            try:
                adapter.validate_python(clean[key])
            except ValidationError:
                raw = clean.pop(key)
                clean["malformed"] = {**clean.get("malformed", {}), key: _salary_scalar(raw)}
        return clean

    @property
    def range_issue(self) -> str | None:
        if self.malformed:
            return "Malformed salary fields"
        if self.minimum is None or self.maximum is None:
            return "Incomplete range"
        if self.minimum > self.maximum:
            return "Reversed range"
        return None


class NormalizedSalary(DomainModel):
    posting_id: Text
    original: SalaryRecord
    origin: Literal["employer-disclosed", "provider-estimated", "unknown", "missing"] = "unknown"
    diagnostics: list[Text] = Field(default_factory=list)
    minimum: Amount | None = None
    maximum: Amount | None = None
    midpoint: Amount | None = None
    currency: Currency | None = None
    period: SalaryPeriod | None = None
    conversion_assumptions: list[Text] = Field(default_factory=list)
    exclusion_reason: Text | None = None

    @model_validator(mode="after")
    def usable_or_excluded(self):
        if self.exclusion_reason is None:
            if self.original.range_issue or None in (
                self.minimum, self.maximum, self.midpoint, self.currency, self.period
            ):
                raise ValueError("Incomplete or malformed range requires exclusion")
            if self.minimum > self.maximum or not math.isclose(
                self.midpoint, self.minimum / 2 + self.maximum / 2, abs_tol=0.005
            ):
                raise ValueError("Invalid normalized range or midpoint")
            converted = (self.currency, self.period) != (self.original.currency, self.original.period)
            if converted and not self.conversion_assumptions:
                raise ValueError("Document currency and period conversions")
        return self


class Relevance(DomainModel):
    relevant: bool
    reason: Text
    score_percent: Percentage | None = None


class JobPosting(DomainModel):
    posting_id: Text = Field(description="Stable internal ID across retries and pages")
    provider: Label
    provider_job_id: Text | None = None
    title: Label
    company_name: Label | None = None
    location: Label | None = None
    location_area: list[Label] = Field(default_factory=list)
    country_code: Country | None = None
    description: Text | None = None
    source_url: Annotated[str, AfterValidator(vacancy_url)] | None = None
    url_identity_safe: bool = True
    published_at: AwareDatetime | None = None
    retrieved_at: AwareDatetime
    employment_type: Label | None = None
    contract_time: Label | None = None
    seniority: SeniorityLevel | None = None
    work_mode: WorkMode | None = None
    salary: SalaryRecord | None = None
    relevance: Relevance | None = None
