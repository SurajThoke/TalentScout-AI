from datetime import datetime, timezone
from uuid import uuid4

from pydantic import AwareDatetime, Field

from .common import Amount, Count, DomainModel, ExecutionEventType, Text


class EventMetadata(DomainModel):
    """Allowlisted telemetry only. Keep user and model content outside events."""

    attempt_number: Count | None = None
    batch_number: Count | None = None
    posting_count: Count | None = None
    request_count: Count | None = None
    retryable: bool | None = None


class PublicExecutionEvent(DomainModel):
    event_id: Text = Field(default_factory=lambda: str(uuid4()))
    run_id: Text
    sequence_number: Count
    timestamp: AwareDatetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    event_type: ExecutionEventType
    node_name: Text
    message: Text = Field(max_length=500, description="Public status from a trusted template")
    duration_seconds: Amount | None = None
    metadata: EventMetadata | None = None


class AgentExecutionEvent(PublicExecutionEvent):
    thread_id: Text


class ProviderUsage(DomainModel):
    provider: Text | None = None
    model_name: Text | None = None
    api_requests: Count | None = None
    input_tokens: Count | None = None
    output_tokens: Count | None = None
    total_tokens: Count | None = None
    duration_seconds: Amount | None = None
