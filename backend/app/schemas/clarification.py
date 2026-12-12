from pydantic import Field, model_validator

from .common import DomainModel, InterruptType, Positive, Text
from .hiring_request import HiringRequest
from .search_plan import SearchPlan


class ClarificationQuestion(DomainModel):
    question_id: Text
    question: Text
    target_field: Text
    suggested_answers: list[Text] = Field(default_factory=list)
    required: bool = True


class ClarificationAnswer(DomainModel):
    question_id: Text
    answer: Text = Field(description="Free text, independent of suggestions")


def _question_ids(questions):
    ids = {q.question_id for q in questions}
    if len(ids) != len(questions):
        raise ValueError("Duplicate question ID")
    return ids


class ClarificationResult(DomainModel):
    clarification_required: bool
    missing_or_ambiguous_fields: list[Text] = Field(default_factory=list)
    questions: list[ClarificationQuestion] = Field(default_factory=list, max_length=3)
    explanation: Text = Field(max_length=500)

    @model_validator(mode="after")
    def check_questions(self):
        if bool(_question_ids(self.questions)) != self.clarification_required:
            raise ValueError("Ask one to three questions only when clarification is required")
        return self


class ClarificationExchange(DomainModel):
    questions: list[ClarificationQuestion] = Field(min_length=1, max_length=3)
    answers: list[ClarificationAnswer] = Field(default_factory=list)
    round_number: Positive
    resolved: bool

    @model_validator(mode="after")
    def check_answers(self):
        asked = _question_ids(self.questions)
        answered = {a.question_id for a in self.answers}
        if len(answered) != len(self.answers) or not answered <= asked:
            raise ValueError("Expected a single answer per known question ID")
        if self.resolved and any(q.required and q.question_id not in answered for q in self.questions):
            raise ValueError("Required answer missing")
        return self


class InterruptPayload(DomainModel):
    run_id: Text
    thread_id: Text
    interrupt_type: InterruptType
    clarification_round: Positive | None = None
    hiring_request: HiringRequest | None = None
    editable_fields: list[str] = Field(default_factory=list)
    limits: dict[str, int] = Field(default_factory=dict)
    payload: ClarificationResult | SearchPlan

    @model_validator(mode="after")
    def check_payload(self):
        if self.interrupt_type == InterruptType.CLARIFICATION:
            if not isinstance(self.payload, ClarificationResult) or not self.payload.clarification_required:
                raise ValueError("Expected pending questions")
        elif not isinstance(self.payload, SearchPlan):
            raise ValueError("Expected a search plan")
        return self
