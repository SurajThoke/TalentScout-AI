from pydantic import Field, ValidationInfo, model_validator

from .common import (
    Amount, Count, Country, Currency, DomainModel, Label, Positive,
    SearchAttemptStatus, SeniorityLevel, Text, WorkMode,
)


class SearchPlan(DomainModel):
    industry: Label | None = None
    required_skills: list[Label] = Field(default_factory=list, max_length=40)
    additional_constraints: Text | None = None
    primary_title: Label
    alternative_titles: list[Label] = Field(default_factory=list, max_length=10)
    location: Label
    country_code: Country
    seniority: SeniorityLevel | None = None
    work_mode: WorkMode | None = None
    max_age_days: Positive = Field(le=365)
    target_postings: Positive = Field(le=1000, description="Desired unique sample size")
    min_relevant_postings: Positive
    preferred_currency: Currency | None = None
    strategy: Text = Field(max_length=600)

    @model_validator(mode="after")
    def validate_plan(self, info: ValidationInfo):
        limit = (info.context or {}).get("max_postings_per_run", 1000)
        if not self.min_relevant_postings <= self.target_postings <= limit:
            raise ValueError("Require minimum <= target <= run limit")
        titles = [self.primary_title, *self.alternative_titles]
        if len({t.casefold() for t in titles}) != len(titles):
            raise ValueError("Duplicate title variant")
        return self


class SearchPlanApproval(DomainModel):
    approved: bool = Field(strict=True)
    edited_plan: SearchPlan | None = None
    feedback: Text | None = None


class SearchParameters(DomainModel):
    keyword: Label
    location: Label
    country_code: Country
    page: Positive
    results_per_page: Positive = Field(le=50)
    max_age_days: Positive | None = None


class SearchAttempt(DomainModel):
    attempt_number: Positive
    parameters: list[SearchParameters] = Field(description="Public inputs per attempted page")
    broadening_reason: Text | None = None
    api_requests: Count
    returned_postings: Count
    normalized_postings: Count = 0
    outcome: Label | None = None
    newly_retained: Count
    duplicates: Count
    irrelevant: Count
    provider_result_count: Count | None = Field(None, description="Provider market total, outside sample counts")
    status: SearchAttemptStatus
    duration_seconds: Amount
    warnings: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def sample_bounds(self):
        if self.newly_retained + self.duplicates + self.irrelevant > self.returned_postings:
            raise ValueError("Classified postings exceed returned sample")
        return self
