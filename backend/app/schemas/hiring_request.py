from pydantic import Field

from .common import Country, Currency, DomainModel, Label, SeniorityLevel, Text, WorkMode


class HiringRequest(DomainModel):
    original_request: Text = Field(description="User wording before interpretation")
    job_role: Label | None = None
    location: Label | None = None
    country_code: Country | None = None
    seniority: SeniorityLevel | None = None
    work_mode: WorkMode | None = None
    preferred_currency: Currency | None = None
    industry: Label | None = None
    required_skills: list[Label] = Field(default_factory=list, max_length=40)
    additional_constraints: Text | None = None

    def research_ready(self) -> "ResearchReadyRequest":
        return ResearchReadyRequest.model_validate(self.model_dump())


class ResearchReadyRequest(HiringRequest):
    job_role: Label
    location: Label
    country_code: Country
