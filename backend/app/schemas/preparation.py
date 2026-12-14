from typing import Literal

from pydantic import model_validator

from .analysis import DataQualityReport
from .common import Amount, Count, DomainModel, Percentage, Positive, Text
from .execution import ProviderUsage
from .job_posting import JobPosting
from .search_plan import SearchAttempt


class Observation(DomainModel):
    posting: JobPosting
    attempt: Count
    call: Positive


class Duplicate(DomainModel):
    canonical_id: Text
    duplicate_id: Text
    canonical_call: Positive
    duplicate_call: Positive
    method: Literal["identity", "url", "fingerprint", "near"]
    similarity: float | None
    explanation: Text


class RelevanceAssessment(DomainModel):
    posting_id: Text
    score: Percentage
    classification: Literal["relevant", "irrelevant", "borderline", "insufficient_information"]
    scores: dict[str, Percentage | None]
    applicable: list[str]
    matched: list[str]
    mismatched: list[str]
    unknown: list[str]
    hard_exclusion: str | None
    explanation: Text
    review_required: bool


class EvidenceSufficiencyResult(DomainModel):
    relevant: Count
    minimum: Positive
    target: Positive
    minimum_met: bool
    target_met: bool
    remaining_retries: Count
    remaining: dict[str, Count]
    warnings: list[str]
    reasons: list[str]


class Attempt(DomainModel):
    number: Count
    previous: dict[str, int]
    strategy: dict[str, int]
    reason: Text
    calls: list[SearchAttempt]
    raw: Count
    new_unique: Count
    new_relevant: Count
    duplicates: Count
    rejected: Count
    http: Count
    rounds: Count
    seconds: Amount
    outcome: Text


class ResourceUsage(DomainModel):
    tool_calls: Count
    http_requests: Count
    selection_rounds: Count
    gemini_calls: Count
    groq_calls: Count = 0
    attempt_seconds: Amount


class EvidenceDataset(DomainModel):
    status: Literal["evidence_ready", "no_evidence"]
    postings: list[JobPosting]
    source_calls: dict[str, Positive]
    assessments: list[RelevanceAssessment]
    duplicates: list[Duplicate]
    attempts: list[Attempt]
    quality: DataQualityReport
    sufficiency: EvidenceSufficiencyResult
    assumptions: list[str]
    warnings: list[str]
    provider_usage: dict[str, ProviderUsage]
    resources: ResourceUsage

    @model_validator(mode="after")
    def reconcile(self):
        calls = [c for a in self.attempts for c in a.calls]
        numbers = [c.attempt_number for c in calls]
        if ([a.number for a in self.attempts] != list(range(len(self.attempts)))
                or numbers != list(range(1, len(calls)+1))
                or self.resources.tool_calls != len(calls)
                or self.resources.http_requests != sum(c.api_requests for c in calls)
                or self.resources.selection_rounds != sum(a.rounds for a in self.attempts)
                or self.resources.gemini_calls + self.resources.groq_calls != len(self.provider_usage)
                or self.resources.groq_calls != sum(u.provider == "groq" for u in self.provider_usage.values())
                or self.quality.raw_received != sum(c.returned_postings for c in calls)
                or self.quality.normalized != sum(c.normalized_postings for c in calls)
                or not set(self.source_calls.values()).issubset(numbers)
                or any(d.canonical_call not in numbers or d.duplicate_call not in numbers for d in self.duplicates)):
            raise ValueError("Inconsistent retrieval ledger")
        ids = {p.posting_id for p in self.postings}
        if (ids != set(self.source_calls) or len(ids) != len(self.postings)
                or len(self.duplicates) != self.quality.duplicates
                or len(self.assessments) != self.quality.unique_postings
                or len({a.posting_id for a in self.assessments}) != self.quality.unique_postings
                or ids != {a.posting_id for a in self.assessments if a.classification == "relevant"}
                or len(ids) != self.quality.relevant_postings or len(ids) != self.sufficiency.relevant
                or bool(ids) != (self.status == "evidence_ready")):
            raise ValueError("Inconsistent evidence membership")
        return self
