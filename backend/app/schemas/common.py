"""Shared validation rules for durable domain data."""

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
