import re
from typing import Annotated

from pydantic import AfterValidator, Field, model_validator

from .clarification import ClarificationExchange
from .common import IDs, Amount, ConfidenceLevel, Count, Currency, DomainModel, HiringOutlook, SalaryPeriod, Text
from .evidence import EvidenceRecord
from .search_plan import SearchAttempt, SearchPlan


def _summary(value: str) -> str:
    if not re.search(r'[.!?]$', value) or len(re.split(r'(?<=[.!?])\s+', value)) not in (2, 3):
        raise ValueError("Expected two or three punctuated sentences")
    return value


Summary = Annotated[Text, AfterValidator(_summary), Field(description="Two or three sentences")]


class DraftInsight(DomainModel):
    text: Text
    evidence_ids: IDs = Field(min_length=1, description="Existing metric evidence IDs only")


class BriefDraft(DomainModel):
    """Structured generation target. Application code supplies samples, bands and run history."""

    summary: Summary
    demand: list[DraftInsight] = Field(min_length=1)
    compensation: list[DraftInsight] = Field(min_length=1)
    skills: list[DraftInsight] = Field(min_length=1)
    recommended_title: Text
    priority_skills: list[Text]
    justification: Text
    recommendation_evidence_ids: IDs = Field(min_length=1)
    outlook: HiringOutlook
    outlook_reason: Text


class Insight(DraftInsight):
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


class Recommendations(DomainModel):
    recommended_title: Text
    salary_band: SalaryBand | None = None
    priority_skills: list[Text]
    justification: Text
    evidence_ids: IDs = Field(min_length=1)


class Outlook(DomainModel):
    level: HiringOutlook
    reason: Text
    confidence: ConfidenceLevel
    limitations: list[Text]


class RunNotes(DomainModel):
    original_request: Text
    clarification_history: list[ClarificationExchange]
    search_plan: SearchPlan
    search_attempts: list[SearchAttempt]
    relevant_postings_analysed: Count
    assumptions: list[Text]
    warnings: list[Text]
    limitations: list[Text]


class MarketBrief(DomainModel):
    summary: Summary
    insights: Insights
    recommendations: Recommendations
    hiring_outlook: Outlook
    run_notes: RunNotes
    evidence: list[EvidenceRecord] = Field(description="Application-supplied records indexed by evidence ID")

    @model_validator(mode="after")
    def resolve_evidence(self):
        records = {row.evidence_id: row for row in self.evidence}
        if len(records) != len(self.evidence):
            raise ValueError("Duplicate evidence ID")
        if not set(self.recommendations.evidence_ids) <= records.keys():
            raise ValueError("Missing recommendation evidence")
        for item in self.insights.demand + self.insights.compensation + self.insights.skills:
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
