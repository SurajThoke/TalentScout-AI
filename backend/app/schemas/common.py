"""Shared validation rules for durable domain data."""

import re
from urllib.parse import parse_qsl, urlencode, urlsplit
from enum import StrEnum
from typing import Annotated

from pydantic import (
    AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, HttpUrl,
    StringConstraints,
)


class DomainModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, hide_input_in_errors=True)


def _spaces(value):
    return " ".join(value.split()) if isinstance(value, str) else value


def vacancy_url(value: str, *, sanitize=False) -> str:
    url = HttpUrl(value)
    if url.username or url.password:
        raise ValueError("Private URL")
    parts = urlsplit(str(url))
    keep = []
    for key, val in parse_qsl(parts.query, keep_blank_values=True):
        if (key.lower() in {"id", "job", "jobid", "job_id", "vacancy", "vacancyid", "jk", "gh_jid", "vjk"}
                and re.fullmatch(r"[\w.-]{1,128}", val)):
            keep.append((key, val))
        elif not sanitize and not key.lower().startswith("utm_") and key.lower() not in {"gclid", "fbclid"}:
            raise ValueError("Unsafe URL parameter")
    return parts._replace(query=urlencode(sorted(keep)), fragment="").geturl()


def _public_url(url: HttpUrl) -> str:
    # Accept public permalinks only. Never persist request parameters.
    if url.username or url.password or url.query is not None or url.fragment is not None:
        raise ValueError("Provide a public permalink without credentials, query or fragment")
    return str(url)


def _unique(ids: list[str]) -> list[str]:
    if len(set(ids)) != len(ids):
        raise ValueError("IDs must be unique")
    return ids


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Label = Annotated[Text, BeforeValidator(_spaces)]
Country = Annotated[str, StringConstraints(strip_whitespace=True, pattern="^[A-Za-z]{2}$", to_upper=True)]
Currency = Annotated[str, StringConstraints(strip_whitespace=True, pattern="^[A-Za-z]{3}$", to_upper=True)]
PublicURL = Annotated[str, AfterValidator(lambda value: _public_url(HttpUrl(value)))]
IDs = Annotated[list[Text], AfterValidator(_unique)]
Count = Annotated[int, Field(strict=True, ge=0)]
Positive = Annotated[int, Field(strict=True, gt=0)]
Amount = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
Percentage = Annotated[Amount, Field(le=100)]


def check_sample(support: int, eligible: int, percentage: float | None):
    if support > eligible or (eligible == 0) != (percentage is None):
        raise ValueError("Support cannot exceed eligibility. Percentage is null only for zero eligibility.")


class SeniorityLevel(StrEnum):
    INTERN = "intern"
    ENTRY = "entry"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    PRINCIPAL = "principal"
    EXECUTIVE = "executive"


class WorkMode(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"


class SalaryPeriod(StrEnum):
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    ANNUAL = "annual"


class SalarySource(StrEnum):
    EMPLOYER_DISCLOSED = "employer-disclosed"
    PROVIDER_ESTIMATED = "provider-estimated"
    UNKNOWN = "unknown"


class ConfidenceLevel(StrEnum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class HiringOutlook(StrEnum):
    FAVOURABLE = "Favourable"
    COMPETITIVE = "Competitive"
    HARD_TO_FILL = "Hard to fill"


class RunStatus(StrEnum):
    CANCELLING = "cancelling"
    CREATED = "created"
    RUNNING = "running"
    AWAITING_CLARIFICATION = "awaiting_clarification"
    RETRIEVAL_COMPLETE = "retrieval_complete"
    READY_FOR_SEARCH = "ready_for_search"
    UNRESOLVED = "unresolved"
    AWAITING_PLAN_APPROVAL = "awaiting_plan_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class InterruptType(StrEnum):
    CLARIFICATION = "clarification"
    PLAN_APPROVAL = "plan_approval"


class SearchAttemptStatus(StrEnum):
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class ExecutionEventType(StrEnum):
    INTERRUPT = "interrupt"
    RUN_CANCELLING = "run_cancelling"
    RUN_CANCELLED = "run_cancelled"
    VERIFICATION_STARTED = "verification_started"
    CLAIMS_EXTRACTED = "claims_extracted"
    NUMERICAL_VERIFICATION_COMPLETED = "numerical_verification_completed"
    EVIDENCE_VERIFICATION_COMPLETED = "evidence_verification_completed"
    RECOMMENDATION_VERIFICATION_COMPLETED = "recommendation_verification_completed"
    UNSUPPORTED_CLAIM_DETECTED = "unsupported_claim_detected"
    CRITICAL_ISSUE_DETECTED = "critical_issue_detected"
    CORRECTION_STARTED = "correction_started"
    CORRECTION_COMPLETED = "correction_completed"
    REVERIFICATION_COMPLETED = "reverification_completed"
    VERIFICATION_FALLBACK_ACTIVATED = "verification_fallback_activated"
    REPORT_PUBLICATION_APPROVED = "report_publication_approved"
    REPORT_PUBLICATION_BLOCKED = "report_publication_blocked"
    REPORT_CONTEXT_PREPARED = "report_context_prepared"
    REPORT_GENERATION_STARTED = "report_generation_started"
    STRUCTURED_NARRATIVE_RECEIVED = "structured_narrative_received"
    NARRATIVE_VALIDATION_COMPLETED = "narrative_validation_completed"
    NARRATIVE_VALIDATION_FAILED = "narrative_validation_failed"
    REPORT_CORRECTION_STARTED = "report_correction_started"
    DETERMINISTIC_FALLBACK_ACTIVATED = "deterministic_fallback_activated"
    MARKET_BRIEF_ASSEMBLED = "market_brief_assembled"
    JSON_EXPORT_GENERATED = "json_export_generated"
    MARKDOWN_EXPORT_GENERATED = "markdown_export_generated"
    REPORT_GENERATION_COMPLETED = "report_generation_completed"
    CONFIDENCE_ASSESSMENT_STARTED = "confidence_assessment_started"
    DEMAND_CONFIDENCE_EVALUATED = "demand_confidence_evaluated"
    COMPENSATION_CONFIDENCE_EVALUATED = "compensation_confidence_evaluated"
    SKILL_CONFIDENCE_EVALUATED = "skill_confidence_evaluated"
    CONFIDENCE_DOWNGRADE_APPLIED = "confidence_downgrade_applied"
    EVIDENCE_LIMITATION_IDENTIFIED = "evidence_limitation_identified"
    HIRING_OUTLOOK_EVALUATED = "hiring_outlook_evaluated"
    PROVISIONAL_OUTLOOK_FALLBACK_APPLIED = "provisional_outlook_fallback_applied"
    CONFIDENCE_ANALYSIS_COMPLETED = "confidence_analysis_completed"
    SKILL_ANALYSIS_STARTED = "skill_analysis_started"
    BATCH_PLANNING_COMPLETED = "batch_planning_completed"
    BATCH_DISPATCHED = "batch_dispatched"
    BATCH_EXTRACTION_STARTED = "batch_extraction_started"
    BATCH_EXTRACTION_COMPLETED = "batch_extraction_completed"
    BATCH_VALIDATION_FAILED = "batch_validation_failed"
    BATCH_RETRY_STARTED = "batch_retry_started"
    BATCH_SPLIT = "batch_split"
    BATCH_PERMANENTLY_FAILED = "batch_permanently_failed"
    SKILL_NORMALIZATION_COMPLETED = "skill_normalization_completed"
    SKILL_AGGREGATION_COMPLETED = "skill_aggregation_completed"
    SKILL_EVIDENCE_GENERATED = "skill_evidence_generated"
    SKILL_ANALYSIS_COMPLETED = "skill_analysis_completed"
    DEMAND_STARTED = "demand_started"
    DEMAND_COMPLETED = "demand_completed"
    SALARY_NORMALIZATION_STARTED = "salary_normalization_started"
    SALARY_NORMALIZATION_COMPLETED = "salary_normalization_completed"
    COMPENSATION_STARTED = "compensation_started"
    COMPENSATION_COMPLETED = "compensation_completed"
    SALARY_COVERAGE_WARNING = "salary_coverage_warning"
    SALARY_EXCLUSION_SUMMARY = "salary_exclusion_summary"
    EVIDENCE_GENERATED = "evidence_generated"
    ANALYTICS_COMPLETED = "analytics_completed"
    DEDUPLICATION_STARTED = "deduplication_started"
    EXACT_DUPLICATES_IDENTIFIED = "exact_duplicates_identified"
    NEAR_DUPLICATES_IDENTIFIED = "near_duplicates_identified"
    DEDUPLICATION_COMPLETED = "deduplication_completed"
    RELEVANCE_STARTED = "relevance_started"
    RELEVANCE_COMPLETED = "relevance_completed"
    QUALITY_COMPLETED = "quality_completed"
    THRESHOLD_EVALUATED = "threshold_evaluated"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    ADAPTIVE_RETRY_STARTED = "adaptive_retry_started"
    STRATEGY_ADAPTED = "strategy_adapted"
    ADAPTIVE_RETRIEVAL_COMPLETED = "adaptive_retrieval_completed"
    RETRY_BUDGET_EXHAUSTED = "retry_budget_exhausted"
    RESOURCE_BUDGET_EXHAUSTED = "resource_budget_exhausted"
    EVIDENCE_FINALIZED = "evidence_finalized"
    PLANNING_STARTED = "planning_started"
    APPROVAL_REQUESTED = "approval_requested"
    PLAN_EDITED = "plan_edited"
    PLAN_CANCELLED = "plan_cancelled"
    TOOL_SELECTION_STARTED = "tool_selection_started"
    TOOL_SELECTED = "tool_selected"
    TOOL_REJECTED = "tool_rejected"
    API_COMPLETED = "api_completed"
    NORMALIZATION_COMPLETED = "normalization_completed"
    BUDGET_EXHAUSTED = "budget_exhausted"
    RETRIEVAL_COMPLETED = "retrieval_completed"
    RUN_STARTED = "run_started"
    NODE_STARTED = "node_started"
    NODE_COMPLETED = "node_completed"
    CLARIFICATION_REQUESTED = "clarification_requested"
    CLARIFICATION_RECEIVED = "clarification_received"
    SEARCH_PLAN_PROPOSED = "search_plan_proposed"
    SEARCH_PLAN_APPROVED = "search_plan_approved"
    TOOL_CALL_STARTED = "tool_call_started"
    TOOL_CALL_COMPLETED = "tool_call_completed"
    SEARCH_RETRY = "search_retry"
    BATCH_COMPLETED = "batch_completed"
    WARNING = "warning"
    VERIFICATION_COMPLETED = "verification_completed"
    AMBIGUITY_DETECTED = "ambiguity_detected"
    RUN_PAUSED = "run_paused"
    REQUEST_REASSESSED = "request_reassessed"
    REQUEST_FINALIZED = "request_finalized"
    PHASE_COMPLETED = "phase_completed"
    RUN_COMPLETED = "run_completed"
    RUN_FAILED = "run_failed"
