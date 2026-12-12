"""Offline contract tests. Report fragments are serialization fixtures only."""

import json

import pytest
from pydantic import ValidationError

from app import schemas as s
from app.schemas.analysis import SkillFrequency
from app.schemas.common import HiringOutlook, SalarySource
from app.schemas.execution import EventMetadata

PLAN = dict(primary_title="Data Engineer", location="Texas", country_code="us",
            target_postings=30, min_relevant_postings=10, max_age_days=30,
            strategy="Use title variants.")
QUESTION = dict(question_id="q1", question="Where?", target_field="location",
                suggested_answers=["Austin"])
POST = dict(posting_id="p", provider="test", provider_job_id="1", title="Engineer",
            source_url="https://example.org/jobs/1", retrieved_at="2026-01-01T00:00:00Z")


@pytest.mark.parametrize("city", ["Bangalore", "Bengaluru", "Austin", "Texas"])
def test_intake(city):
    country, currency = ("in", "inr") if city.startswith("B") else ("us", "usd")
    request = s.HiringRequest(original_request="Hire", job_role=" Data   Engineer ",
                              location=city, country_code=country, preferred_currency=currency)
    ready = request.research_ready()
    assert ready.job_role == "Data Engineer" and ready.location == city
    assert ready.country_code == country.upper() and ready.preferred_currency == currency.upper()
    assert ready.work_mode is ready.seniority is None


def test_partial_request():
    partial = s.HiringRequest(original_request="Help me hire")
    assert partial.job_role is partial.location is partial.country_code is None
    with pytest.raises(ValidationError):
        partial.research_ready()


@pytest.mark.parametrize("questions", [[], [QUESTION, QUESTION],
                                      [dict(QUESTION, question_id=str(i)) for i in range(4)]])
def test_invalid_questions(questions):
    with pytest.raises(ValidationError):
        s.ClarificationResult(clarification_required=True, questions=questions, explanation="Location")


def test_interrupt_and_free_text():
    result = s.ClarificationResult(clarification_required=True, questions=[QUESTION], explanation="Location")
    interrupt = s.InterruptPayload(run_id="r", thread_id="t", interrupt_type="clarification", payload=result)
    assert s.InterruptPayload.model_validate_json(interrupt.model_dump_json()) == interrupt
    exchange = s.ClarificationExchange(questions=result.questions, round_number=1, resolved=True,
                                      answers=[dict(question_id="q1", answer="Bengaluru")])
    assert exchange.answers[0].answer == "Bengaluru"
    with pytest.raises(ValidationError):
        s.InterruptPayload(run_id="r", thread_id="t", interrupt_type="plan_approval", payload=result)


@pytest.mark.parametrize("change", [
    dict(target_postings=0), dict(min_relevant_postings=31), dict(max_age_days=-1),
    dict(alternative_titles=[" data   ENGINEER "]), dict(country_code="USA"),
    dict(preferred_currency="US1"), dict(alternative_titles=["ETL", "etl"]),
])
def test_invalid_plan(change):
    with pytest.raises(ValidationError):
        s.SearchPlan(**(PLAN | change))


def test_context_limit():
    with pytest.raises(ValidationError):
        s.SearchPlan.model_validate(PLAN, context={"max_postings_per_run": 20})


def test_sparse_posting_and_unknown_salary():
    job = s.JobPosting(**POST)
    assert job.salary is job.description is job.company_name is job.published_at is None
    salary = s.SalaryRecord(minimum=10)
    assert salary.currency is salary.period is salary.provider_estimate is None
    assert salary.source == SalarySource.UNKNOWN
    assert s.SalaryRecord(source="provider-estimated").source != s.SalaryRecord(source="employer-disclosed").source


@pytest.mark.parametrize("salary", [
    dict(minimum=-1), dict(minimum=30, maximum=20), dict(maximum=10),
    dict(minimum="unavailable"), dict(maximum=float("inf")), dict(period="sometimes"),
    "negotiable", dict(excerpt=[]),
])
def test_invalid_salary_survives(salary):
    job = s.JobPosting(**POST, salary=salary)
    assert job.salary.range_issue
    assert s.JobPosting.model_validate_json(job.model_dump_json()) == job
    with pytest.raises(ValidationError):
        s.NormalizedSalary(original=job.salary, posting_id="p")
    excluded = s.NormalizedSalary(original=job.salary, posting_id="p", exclusion_reason=job.salary.range_issue)
    assert excluded.midpoint is None


@pytest.mark.parametrize("change", [
    dict(source_url="ftp://example.org"), dict(source_url="https://user:pass@example.org"),
    dict(source_url="https://example.org/?app_key=test"), dict(retrieved_at="2026-01-01T00:00:00"),
])
def test_posting_safety(change):
    with pytest.raises(ValidationError):
        s.JobPosting(**(POST | change))


@pytest.mark.parametrize("percentage", [-1, 101, float("nan"), None])
def test_percentage_bounds(percentage):
    with pytest.raises(ValidationError):
        SkillFrequency(canonical_name="Python", supporting_count=0, eligible_analysed=1,
                       percentage=percentage, supporting_posting_ids=[])


def test_empty_compensation():
    data = dict(total_eligible=0, employer_disclosed=0, provider_estimated=0, usable_normalized=0,
                supporting_posting_ids=[], methodology="Test")
    assert s.CompensationAnalysis(**data, disclosure_percentage=None).median is None
    with pytest.raises(ValidationError):
        s.CompensationAnalysis(**data, disclosure_percentage=0)


def test_invalid_labels():
    with pytest.raises(ValidationError):
        s.ConfidenceAssessment(level="Certain", supporting_sample_size=0, eligible_sample_size=0,
                               coverage_percentage=None, justification="Test")
    with pytest.raises(ValueError):
        HiringOutlook("Easy")


def test_brief_contract():
    insight = [dict(text="Fixture", confidence="Low", supporting_count=0, evidence_ids=["e"])]
    brief = s.MarketBrief(
        summary="Serialization fixture. No findings.",
        insights=dict(demand=insight, compensation=insight, skills=insight),
        recommendations=dict(recommended_title="Fixture", priority_skills=[], justification="Test",
                             evidence_ids=["e"]),
        hiring_outlook=dict(level="Competitive", reason="Fixture", confidence="Low", limitations=[]),
        run_notes=dict(original_request="Test", clarification_history=[], search_plan=PLAN,
                       search_attempts=[], relevant_postings_analysed=0, assumptions=[], warnings=[], limitations=[]),
        evidence=[dict(evidence_id="e", metric_id="sample.size", computed_value=0, unit="postings",
                       supporting_posting_ids=[], supporting_count=0, eligible_count=0, methodology="Fixture")],
    )
    assert s.MarketBrief.model_validate_json(brief.model_dump_json()) == brief
    data = brief.model_dump()
    data["recommendations"]["salary_band"] = dict(minimum=1, maximum=2, currency="USD",
                                                 period="annual", evidence_ids=["e"])
    with pytest.raises(ValidationError):
        s.MarketBrief.model_validate(data)
    assert "evidence" not in s.BriefDraft.model_json_schema()["properties"]


def test_public_events():
    event = s.AgentExecutionEvent(run_id="r", thread_id="t", sequence_number=1,
                                  event_type="node_started", node_name="intake", message="Started")
    assert json.loads(event.model_dump_json())["event_type"] == "node_started"
    assert s.AgentExecutionEvent.model_validate_json(event.model_dump_json()) == event
    assert s.ProviderUsage().total_tokens is None
    with pytest.raises(ValidationError):
        EventMetadata(prompt="private")


def test_explicit_approval():
    with pytest.raises(ValidationError):
        s.SearchPlanApproval(approved="yes")


def test_zero_quality_denominator():
    quality = dict(total_collected=0, unique_postings=0, relevant_postings=0, duplicates=0,
                   irrelevant=0, missing_description_count=0, missing_employer_count=0,
                   employer_disclosed=0, provider_estimated=0, skill_eligible=0, skill_successful=0,
                   last_7_days=0, last_14_days=0, last_30_days=0, missing_date_count=0)
    assert s.DataQualityReport(**quality, skill_extraction_coverage=None).relevant_postings == 0
    with pytest.raises(ValidationError):
        s.DataQualityReport(**quality, skill_extraction_coverage=0)


def test_documented_conversion_required():
    values = dict(original=s.SalaryRecord(minimum=10, maximum=20), posting_id="p",
                  minimum=10, maximum=20, midpoint=15, currency="USD", period="annual")
    with pytest.raises(ValidationError):
        s.NormalizedSalary(**values)
    assert s.NormalizedSalary(**values, conversion_assumptions=["Units verified separately"]).midpoint == 15
