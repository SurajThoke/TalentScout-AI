import re
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, Field, model_validator

from .analysis import DemandAnalysis, CompensationAnalysis, SkillAnalysis, DataQualityReport
from .confidence import Outlook, QualifiedOutlook, Limitation
from .hiring_request import ResearchReadyRequest
from .execution import ProviderUsage
from .clarification import ClarificationExchange
from .common import IDs, Amount, ConfidenceLevel, Count, Currency, DomainModel, SalaryPeriod, Text
from .evidence import ConfidenceAssessment, EvidenceRecord, VerificationResult
from .search_plan import SearchAttempt, SearchPlan, SearchPlanApproval


def _summary(value: str) -> str:
    if not re.search(r'[.!?]$', value) or len(re.split(r'(?<=[.!?])\s+', value)) not in (2, 3):
        raise ValueError("Expected two or three punctuated sentences")
    return value


Summary = Annotated[Text, AfterValidator(_summary), Field(description="Two or three sentences")]
SUMMARY_CAVEAT = (
    "Write one short qualitative sentence ending in a period about a limitation of the sample. "
    "Do not include placeholders, braces, numbers or factual values."
)


class DraftInsight(DomainModel):
    metric_id: Text
    employer: Text | None = None
    text: Text
    evidence_ids: IDs


class BriefDraft(DomainModel):
    """Structured generation target. Application code supplies samples, bands and run history."""

    summary_caveat: Text = Field(description=SUMMARY_CAVEAT)
    demand: DraftInsight
    compensation: DraftInsight
    skills: DraftInsight
    recommended_title: Text
    salary_reference: Literal["compensation.salary"] | None
    priority_skills: IDs
    title_reason: Text
    salary_reason: Text
    skills_reason: Text
    additional_limitations: list[Text] = Field(default_factory=list, max_length=3)


class Insight(DomainModel):
    insight_id: Text | None = None
    title: Text | None = None
    metric_ids: IDs = Field(default_factory=list)
    limitations: list[Text] = Field(default_factory=list)
    text: Text
    evidence_ids: IDs
    confidence: ConfidenceLevel
    supporting_count: Count


class Insights(DomainModel):
    demand: list[Insight] = Field(min_length=1)
    compensation: list[Insight] = Field(min_length=1)
    skills: list[Insight] = Field(min_length=1)


class SalaryBand(DomainModel):
    minimum: Amount
    maximum: Amount
    currency: Currency
    period: SalaryPeriod
    evidence_ids: IDs = Field(min_length=1)

    @model_validator(mode="after")
    def ordered(self):
        if self.maximum < self.minimum:
            raise ValueError("Reversed band")
        return self


class Recommendation(Insight):
    recommendation_id: Text
    category: Literal["job_title", "salary_benchmark", "priority_skills"]
    status: Literal["available", "unavailable", "unvalidated"]
    value: Text | SalaryBand | list[Text] | None


class Recommendations(DomainModel):
    items: list[Recommendation] = Field(default_factory=list)
    recommended_title: Text
    salary_band: SalaryBand | None = None
    priority_skills: list[Text]
    justification: Text
    evidence_ids: IDs


class RunNotes(DomainModel):
    approval: SearchPlanApproval | None = None
    retries: Count = 0
    quality: DataQualityReport | None = None
    reference_time: AwareDatetime | None = None
    stop_reason: Text | None = None
    original_request: Text
    clarification_history: list[ClarificationExchange]
    search_plan: SearchPlan
    search_attempts: list[SearchAttempt]
    relevant_postings_analysed: Count
    assumptions: list[Text]
    warnings: list[Text]
    limitations: list[Text]


class Generation(DomainModel):
    method: Literal["LLM-assisted", "Deterministic fallback"]
    fallback_reason: Text | None
    context_bytes: Count
    calls: Count
    corrections: Count
    errors: list[Text]
    usage: list[ProviderUsage]
    verification: Literal["pending", "verified"] = "pending"


class MarketBrief(DomainModel):
    verification: VerificationResult | None = None
    schema_version: Literal["1.0"] = "1.0"
    report_id: Text | None = None
    request: ResearchReadyRequest | None = None
    demand: DemandAnalysis | None = None
    compensation: CompensationAnalysis | None = None
    skills: SkillAnalysis | None = None
    confidence: dict[str, ConfidenceAssessment] = Field(default_factory=dict)
    limitations: list[Limitation] = Field(default_factory=list)
    generation: Generation | None = None
    summary: Summary
    insights: Insights
    recommendations: Recommendations
    hiring_outlook: QualifiedOutlook | Outlook
    run_notes: RunNotes
    evidence: list[EvidenceRecord] = Field(description="Application-supplied records indexed by evidence ID")

    @model_validator(mode="after")
    def resolve_evidence(self):
        records = {row.evidence_id: row for row in self.evidence}
        if len(records) != len(self.evidence):
            raise ValueError("Duplicate evidence ID")
        if not set(self.recommendations.evidence_ids) <= records.keys():
            raise ValueError("Missing recommendation evidence")
        if self.generation:
            if not self.report_id or not self.request or not isinstance(self.hiring_outlook, QualifiedOutlook):
                raise ValueError("Incomplete generated report")
            if [r.category for r in self.recommendations.items] != ["job_title", "salary_benchmark", "priority_skills"]:
                raise ValueError("Missing recommendation category")
            for row in [self.hiring_outlook, *self.confidence.values(), *self.limitations]:
                if not set(row.evidence_ids) <= records.keys():
                    raise ValueError("Unresolved evidence")
        for item in self.insights.demand + self.insights.compensation + self.insights.skills + self.recommendations.items:
            if not set(item.evidence_ids) <= records.keys():
                raise ValueError("Missing insight evidence")
            ids = {pid for key in item.evidence_ids for pid in records[key].supporting_posting_ids}
            if len(ids) != item.supporting_count:
                raise ValueError("Insight count differs from distinct cited postings")
        band = self.recommendations.salary_band
        if band:
            for key in band.evidence_ids:
                row = records.get(key)
                if not (row and row.metric_id.startswith("compensation.salary.")
                        and row.supporting_count and isinstance(row.computed_value, (int, float))
                        and row.unit == f"{band.currency}/{band.period.value}"):
                    raise ValueError("Band needs observed compensation evidence in matching units")
        return self
