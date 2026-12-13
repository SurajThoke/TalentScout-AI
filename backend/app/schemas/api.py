"""Public contracts. No checkpoint identifiers or provider objects."""
from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, Field

from app.schemas import HiringRequest, ClarificationResult, SearchPlan, SearchPlanApproval, EvidenceRecord
from app.schemas.clarification import ClarificationAnswer
from app.schemas.common import Currency, DomainModel, InterruptType, Label, Text


class Start(HiringRequest):
    original_request: Text = Field(validation_alias=AliasChoices("original_request", "request"))
    job_role: Label | None = Field(None, validation_alias=AliasChoices("job_role", "role"))
    preferred_currency: Currency | None = Field(
        None, validation_alias=AliasChoices("preferred_currency", "currency"))


class Resume(DomainModel):
    interrupt_id: Text
    response: list[ClarificationAnswer] | SearchPlanApproval


class Pending(DomainModel):
    interrupt_id: str
    interrupt_type: InterruptType
    payload: ClarificationResult | SearchPlan
    allowed_actions: list[str]
    editable_fields: list[str]
    limits: dict[str, int]
    clarification_round: int | None


class Problem(DomainModel):
    code: str
    message: str
    retryable: bool = False
    run_id: str | None = None


class Snapshot(DomainModel):
    run_id: str
    status: Literal["created", "running", "awaiting_clarification", "awaiting_plan_approval",
                    "cancelling", "completed", "failed", "cancelled"]
    stage: str
    created_at: datetime
    updated_at: datetime
    elapsed_seconds: float
    latest_sequence: int
    pending_interrupt: InterruptType | None
    collected: int | None
    relevant: int | None
    batches_planned: int | None
    batch_attempts_finished: int
    report_available: bool
    verification_status: str | None
    reason: Problem | None


class Accepted(Snapshot):
    capability: str
    url: str


class EvidencePage(DomainModel):
    total: int
    offset: int
    items: list[EvidenceRecord]
