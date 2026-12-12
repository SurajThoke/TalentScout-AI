from datetime import date

from pydantic import Field, model_validator

from .common import (
    IDs, Amount, Count, Currency, DomainModel, Label, Percentage, SalaryPeriod,
    Text, check_sample,
)
from .job_posting import NormalizedSalary


class Freshness(DomainModel):
    last_7_days: Count
    last_14_days: Count
    last_30_days: Count
    missing_date_count: Count

    @model_validator(mode="after")
    def nested_windows(self):
        if not self.last_7_days <= self.last_14_days <= self.last_30_days:
            raise ValueError("Freshness counts must be cumulative")
        return self


class DemandAnalysis(Freshness):
    total_relevant_unique: Count
    unique_employers: Count
    top_employers: dict[Label, Count]
    title_distribution: dict[Label, Count]
    date_distribution: dict[date, Count]
    missing_employer_count: Count
    supporting_posting_ids: IDs

    @model_validator(mode="after")
    def sample_bounds(self):
        if max(self.unique_employers + self.missing_employer_count,
               self.last_30_days + self.missing_date_count) > self.total_relevant_unique:
            raise ValueError("Employer or date counts exceed sample")
        return self


class CompensationAnalysis(DomainModel):
    total_eligible: Count
    employer_disclosed: Count
    provider_estimated: Count
    disclosure_percentage: Percentage | None = Field(description="Employer-disclosed / total eligible postings × 100")
    usable_normalized: Count
    median: Amount | None = None
    percentile_25: Amount | None = None
    percentile_75: Amount | None = None
    minimum: Amount | None = None
    maximum: Amount | None = None
    currency: Currency | None = None
    period: SalaryPeriod | None = None
    excluded_records: list[NormalizedSalary] = Field(default_factory=list)
    supporting_posting_ids: IDs
    methodology: Text
    limitations: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_sample(self):
        check_sample(self.employer_disclosed + self.provider_estimated, self.total_eligible, self.disclosure_percentage)
        stats = [x for x in (self.minimum, self.percentile_25, self.median,
                             self.percentile_75, self.maximum) if x is not None]
        if stats and not (self.usable_normalized and self.currency and self.period):
            raise ValueError("Salary statistics require a usable sample and units")
        if stats != sorted(stats) or self.usable_normalized > self.total_eligible:
            raise ValueError("Invalid statistics or sample size")
        if any(not row.exclusion_reason for row in self.excluded_records):
            raise ValueError("Missing exclusion reason")
        return self


class SkillFrequency(DomainModel):
    canonical_name: Label
    aliases: list[Label] = Field(default_factory=list)
    supporting_count: Count
    eligible_analysed: Count
    percentage: Percentage | None = Field(description="Supporting / eligible analysed postings × 100")
    supporting_posting_ids: IDs

    @model_validator(mode="after")
    def check_counts(self):
        check_sample(self.supporting_count, self.eligible_analysed, self.percentage)
        if len(self.supporting_posting_ids) != self.supporting_count:
            raise ValueError("Skill support must match posting IDs")
        return self


class SkillAnalysis(DomainModel):
    total_eligible: Count
    successfully_analysed: Count
    failed_extractions: Count
    frequencies: list[SkillFrequency]
    required: list[SkillFrequency] = Field(default_factory=list)
    preferred: list[SkillFrequency] = Field(default_factory=list)
    limitations: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def sample_bounds(self):
        if self.successfully_analysed + self.failed_extractions > self.total_eligible:
            raise ValueError("Extractions exceed eligible postings")
        for skill in self.frequencies + self.required + self.preferred:
            if skill.eligible_analysed > self.successfully_analysed:
                raise ValueError("Skill denominator exceeds successful extractions")
        return self


class SkillExtraction(DomainModel):
    required: list[Label] = Field(default_factory=list)
    preferred: list[Label] = Field(default_factory=list)
    unspecified: list[Label] = Field(default_factory=list)


class BatchAnalysisResult(DomainModel):
    batch_id: Text
    posting_ids: IDs = Field(min_length=1)
    extraction_results: dict[Text, SkillExtraction]
    successful_ids: IDs
    failed_ids: IDs
    warnings: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_partition(self):
        ok, failed = set(self.successful_ids), set(self.failed_ids)
        if ok & failed or ok | failed != set(self.posting_ids) or ok != set(self.extraction_results):
            raise ValueError("Each input needs exactly one extraction or failure")
        return self


class DataQualityReport(Freshness):
    """Missing fields and freshness are measured over relevant postings."""

    raw_received: Count = 0
    normalized: Count = 0
    over_capacity: Count = 0
    rejected_raw: Count = 0
    exact_duplicates: Count = 0
    near_duplicates: Count = 0
    borderline: Count = 0
    insufficient_information: Count = 0
    missing_source_url_count: Count = 0
    unknown_salary_source: Count = 0
    salary_available: Count = 0
    duplicate_rate: Percentage | None = None
    acceptance_rate: Percentage | None = None
    description_coverage: Percentage | None = None
    source_url_coverage: Percentage | None = None
    employer_coverage: Percentage | None = None
    date_coverage: Percentage | None = None
    salary_availability: Percentage | None = None
    total_collected: Count
    unique_postings: Count
    relevant_postings: Count
    duplicates: Count
    irrelevant: Count
    missing_description_count: Count
    missing_employer_count: Count
    employer_disclosed: Count
    provider_estimated: Count
    skill_eligible: Count
    skill_successful: Count
    skill_extraction_coverage: Percentage | None = Field(description="Successful / eligible skill extractions × 100")
    warnings: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_quality(self):
        check_sample(self.skill_successful, self.skill_eligible, self.skill_extraction_coverage)
        if (self.unique_postings + self.duplicates != self.total_collected
                or self.relevant_postings + self.irrelevant + self.borderline
                + self.insufficient_information != self.unique_postings
                or self.raw_received != self.normalized + self.rejected_raw
                or self.normalized != self.total_collected + self.over_capacity
                or self.duplicates != self.exact_duplicates + self.near_duplicates
                or self.salary_available != self.employer_disclosed + self.provider_estimated
                + self.unknown_salary_source
                or max(self.salary_available, self.missing_source_url_count) > self.relevant_postings):
            raise ValueError("Collection counts do not reconcile")
        if max(self.skill_eligible, self.missing_description_count, self.missing_employer_count,
               self.last_30_days + self.missing_date_count,
               self.employer_disclosed + self.provider_estimated) > self.relevant_postings:
            raise ValueError("Quality counts exceed relevant postings")
        return self
