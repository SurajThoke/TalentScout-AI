from typing import Annotated, Literal

from pydantic import JsonValue, AfterValidator, Field, model_validator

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


Severity = Literal["critical", "warning", "informational"]


class VerificationClaim(DomainModel):
    claim_id: Text
    category: Text
    section: Text
    metric_id: Text
    reported: JsonValue
    unit: Text | None = None
    evidence_ids: list[Text] = Field(default_factory=list)
    posting_ids: list[Text] = Field(default_factory=list)
    confidence: ConfidenceLevel | None = None


class VerificationCheck(DomainModel):
    check_id: Text
    claim_id: Text
    rule: Text
    reported: JsonValue
    expected: JsonValue
    status: Literal["passed", "failed", "not_automatically_verifiable", "not_applicable"]
    severity: Severity
    explanation: Text
    evidence_ids: list[Text]


class VerificationIssue(DomainModel):
    issue_id: Text
    posting_id: Text | None = None
    claim_id: Text
    category: Text
    severity: Severity
    description: Text
    strategy: Text
    blocks_publication: bool


class Correction(DomainModel):
    strategy: Literal["rebuild", "fallback"]
    affected_ids: IDs
    corrected_ids: IDs = Field(default_factory=list)


class VerificationResult(DomainModel):
    policy_version: Text = "11.1"
    claims: list[VerificationClaim] = Field(default_factory=list)
    checks: list[VerificationCheck] = Field(default_factory=list)
    issues: list[VerificationIssue] = Field(default_factory=list)
    history: list[Correction] = Field(default_factory=list)
    inspected: Count = 0
    passed: Count = 0
    failed: Count = 0
    unverified: Count = 0
    not_applicable: Count = 0
    critical_count: Count = 0
    warning_count: Count = 0
    duration_seconds: float = Field(default=0, ge=0)
    publication_eligible: bool = False
    limitations: list[Text] = Field(default_factory=list)
    digest: str = ""
    status: Literal["pending", "verified", "failed"]
    verified_claim_ids: IDs
    invalid_claim_ids: IDs
    validation_errors: list[Text] = Field(default_factory=list)
    correction_attempt_count: Count = 0

    @model_validator(mode="after")
    def consistent_status(self):
        if self.claims:
            ids = {c.claim_id for c in self.claims}
            checks = {c.claim_id: c.status for c in self.checks}
            if (len(ids) != len(self.claims) or ids != checks.keys() or self.inspected != len(ids)
                    or len(checks) != len(self.checks)
                    or self.passed != len(self.verified_claim_ids) or self.failed != len(self.invalid_claim_ids)
                    or self.critical_count != sum(i.severity == "critical" for i in self.issues)
                    or self.warning_count != sum(i.severity == "warning" for i in self.issues)
                    or {k for k, v in checks.items() if v == "passed"} != set(self.verified_claim_ids)
                    or {k for k, v in checks.items() if v == "failed"} != set(self.invalid_claim_ids)):
                raise ValueError("Audit totals do not reconcile")
        if self.publication_eligible and (
            self.status != "verified" or self.failed or self.critical_count or not self.digest
            or any(i.blocks_publication for i in self.issues)
            or not self.passed or self.inspected != len(self.claims)
            or self.inspected != self.passed + self.failed + self.unverified + self.not_applicable
        ):
            raise ValueError("Invalid publication decision")
        if set(self.verified_claim_ids).intersection(self.invalid_claim_ids):
            raise ValueError("Conflicting claim statuses")
        if self.status == "verified" and (self.invalid_claim_ids or self.validation_errors):
            raise ValueError("Unresolved errors prevent verification")
        return self
