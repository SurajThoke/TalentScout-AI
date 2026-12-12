from typing import Annotated, Literal

from pydantic import AfterValidator, Field, model_validator

from .common import IDs, ConfidenceLevel, Count, DomainModel, Percentage, Text, check_sample, vacancy_url


class EvidenceReference(DomainModel):
    posting_id: Text
    provider: Text
    source_url: Annotated[str, AfterValidator(vacancy_url)] | None
    excerpt: Text | None = None
    field_reference: Text | None = None


class EvidenceRecord(DomainModel):
    evidence_id: Text
    metric_id: Text = Field(description="Stable identifier for a deterministic metric")
    computed_value: int | float | Text | None
    unit: Text
    supporting_posting_ids: IDs
    supporting_count: Count
    eligible_count: Count
    methodology: Text
    references: list[EvidenceReference] = Field(default_factory=list)
    limitations: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_support(self):
        ids = set(self.supporting_posting_ids)
        if len(ids) != self.supporting_count or self.supporting_count > self.eligible_count:
            raise ValueError("Inconsistent evidence sample")
        if any(ref.posting_id not in ids for ref in self.references):
            raise ValueError("Reference outside supporting sample")
        return self


class ConfidenceAssessment(DomainModel):
    assessment_id: Text
    metric_id: Text
    base_level: ConfidenceLevel
    evidence_ids: IDs
    rules: list[Text]
    downgrade_reasons: list[Text]
    available: bool
    quality_counts: dict[Text, Count] = Field(default_factory=dict)
    eligible_extraction_coverage: Percentage | None = None
    validation_warnings: list[Text] = Field(default_factory=list)
    level: ConfidenceLevel
    supporting_sample_size: Count
    eligible_sample_size: Count
    coverage_percentage: Percentage | None = Field(description="Supporting / eligible sample size × 100")
    justification: Text = Field(max_length=500)
    limitations: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_coverage(self):
        check_sample(self.supporting_sample_size, self.eligible_sample_size, self.coverage_percentage)
        if self.eligible_sample_size and self.coverage_percentage != 100 * self.supporting_sample_size / self.eligible_sample_size:
            raise ValueError("Incorrect confidence denominator")
        return self


class VerificationResult(DomainModel):
    status: Literal["pending", "verified", "failed"]
    verified_claim_ids: IDs
    invalid_claim_ids: IDs
    validation_errors: list[Text] = Field(default_factory=list)
    correction_attempt_count: Count = 0

    @model_validator(mode="after")
    def consistent_status(self):
        if set(self.verified_claim_ids).intersection(self.invalid_claim_ids):
            raise ValueError("Conflicting claim statuses")
        if self.status == "verified" and (self.invalid_claim_ids or self.validation_errors):
            raise ValueError("Unresolved errors prevent verification")
        return self
