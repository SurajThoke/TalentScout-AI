"""Checkpoint data only. Nodes return partial updates to the declared channels."""

from datetime import datetime, timezone
from typing import Annotated, Literal, TypedDict
from uuid import uuid4

from pydantic import AwareDatetime, TypeAdapter

from app import schemas as s
from app.schemas.confidence import ConfidenceSummary, Limitation, QualifiedOutlook
from app.schemas import preparation as prep
from app.schemas.common import RunStatus, Text


def merge_batches(left: list[s.BatchAnalysisResult], right: list[s.BatchAnalysisResult]) -> list[s.BatchAnalysisResult]:
    """A retry replaces its complete batch. Stable ordering ignores worker completion order."""
    batches = {row.batch_id: row for row in left + right}
    return [batches[key] for key in sorted(batches)]


def merge_events(left: list[s.AgentExecutionEvent], right: list[s.AgentExecutionEvent]) -> list[s.AgentExecutionEvent]:
    """One logical event per run sequence slot, even if a retry creates a fresh UUID."""
    events = {}
    slots = set()
    for event in left + right:
        slot = (event.run_id, event.sequence_number)
        if event.event_id not in events and slot not in slots:
            events[event.event_id] = event
            slots.add(slot)
    return sorted(events.values(), key=lambda event: event.sequence_number)


def merge_warnings(left: list[str], right: list[str]) -> list[str]:
    return list(dict.fromkeys(left + right))


class AgentState(TypedDict):
    run_id: str
    thread_id: str
    status: RunStatus
    created_at: AwareDatetime
    original_input: str
    hiring_request: s.ResearchReadyRequest | s.HiringRequest | None
    clarification_assessment: s.ClarificationResult | None
    clarification_history: list[s.ClarificationExchange]
    clarification_round: int
    plan_fallback: bool
    selection_rounds: int
    seen_call_ids: list[str]
    pending_calls: list[dict]
    tool_summaries: list[dict]
    stop_reason: str | None
    plan_approval: s.SearchPlanApproval | None
    search_plan: s.SearchPlan | None
    search_attempts: list[s.SearchAttempt]
    search_retry_count: int
    observations: list[prep.Observation]
    canonical: list[prep.Observation]
    duplicates: list[prep.Duplicate]
    assessments: list[prep.RelevanceAssessment]
    attempts: list[prep.Attempt]
    strategy: dict[str, int]
    adjustment: str
    attempt_started: float
    sufficiency: prep.EvidenceSufficiencyResult | None
    dataset: prep.EvidenceDataset | None
    raw_postings: list[s.JobPosting]
    relevant_postings: list[s.JobPosting]
    skill_plan: dict
    batch_results: Annotated[list[s.BatchAnalysisResult], merge_batches]
    analytics_status: Literal["analytics_ready", "partial"] | None
    analysis_reference: AwareDatetime | None
    normalized_salaries: list[s.NormalizedSalary]
    demand_analysis: s.DemandAnalysis | None
    compensation_analysis: s.CompensationAnalysis | None
    skill_analysis: s.SkillAnalysis | None
    data_quality: s.DataQualityReport | None
    evidence_records: list[s.EvidenceRecord]
    verification_result: s.VerificationResult | None
    confidence_assessments: dict[str, s.ConfidenceAssessment]
    confidence_policy_version: str | None
    confidence_limitations: list[Limitation]
    confidence_warnings: list[str]
    hiring_outlook: QualifiedOutlook | None
    confidence_summary: ConfidenceSummary | None
    report: dict
    report_exports: dict
    final_brief: s.MarketBrief | None
    candidate_brief: s.MarketBrief | None
    initial_verification: s.VerificationResult | None
    publication_eligible: bool
    assumptions: list[str]
    warnings: Annotated[list[str], merge_warnings]
    errors: list[str]
    execution_events: Annotated[list[s.AgentExecutionEvent], merge_events]
    provider_usage: dict[str, s.ProviderUsage]


def create_initial_state(original_input: str, *, thread_id: str | None = None) -> AgentState:
    text = TypeAdapter(Text)
    return AgentState(
        run_id=str(uuid4()),
        thread_id=str(uuid4()) if thread_id is None else text.validate_python(thread_id),
        status=RunStatus.CREATED,
        created_at=datetime.now(timezone.utc),
        original_input=text.validate_python(original_input),
        hiring_request=None,
        clarification_assessment=None,
        clarification_history=[],
        clarification_round=0,
        plan_fallback=False,
        selection_rounds=0,
        seen_call_ids=[],
        pending_calls=[],
        tool_summaries=[],
        stop_reason=None,
        plan_approval=None,
        search_plan=None,
        search_attempts=[],
        search_retry_count=0,
        observations=[], canonical=[], duplicates=[], assessments=[], attempts=[],
        strategy={}, adjustment="Initial approved search", attempt_started=0.0,
        sufficiency=None, dataset=None,
        raw_postings=[],
        relevant_postings=[],
        skill_plan={}, batch_results=[],
        analytics_status=None, analysis_reference=None, normalized_salaries=[],
        demand_analysis=None,
        compensation_analysis=None,
        skill_analysis=None,
        data_quality=None,
        evidence_records=[],
        verification_result=None,
        confidence_assessments={},
        confidence_policy_version=None, confidence_limitations=[], confidence_warnings=[],
        hiring_outlook=None, confidence_summary=None,
        report={}, report_exports={},
        final_brief=None,
        candidate_brief=None, initial_verification=None, publication_eligible=False,
        assumptions=[],
        warnings=[],
        errors=[],
        execution_events=[],
        provider_usage={},
    )
