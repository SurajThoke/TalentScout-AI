"""Real LangGraph, offline model boundary."""

from unittest.mock import Mock

import pytest
from pydantic import TypeAdapter, ValidationError

from app.agent.state import AgentState
from app.config import Settings
from app.providers import gemini
from app.providers.errors import (
    ProviderAuthenticationError, ProviderRateLimitError, ProviderTimeoutError,
)
from app.schemas import ResearchReadyRequest
from app.services.agent import AgentService


def result(role="Engineer", location="Texas", country="US", **extra):
    return dict(job_role=role, location=location, country_code=country, ambiguous=[], **extra), None


@pytest.fixture
def agent(monkeypatch):
    monkeypatch.setattr(gemini, "create_model", Mock())
    invoke = Mock(return_value=result())
    monkeypatch.setattr(gemini, "invoke", invoke)
    service = AgentService(Settings(_env_file=None, google_api_key="secret-marker",
                                    max_clarification_rounds=2), intake_only=True)
    return service, invoke


def answer(value, key="1-job_role"):
    return {"question_id": key, "answer": value}


@pytest.mark.parametrize("role,place,code,currency", [
    ("Data Analyst", "Bangalore", "IN", "INR"), ("Java Developer", "Pune", "IN", "INR"),
    ("Senior Python Developer", "London", "GB", "GBP"),
    ("Software Engineer", "Austin, Texas", "US", "USD"),
])
def test_clear(agent, role, place, code, currency):
    service, model = agent
    model.return_value = result(role, place, code)
    state = service.start(f"{role}, {place}")
    assert state["status"] == "ready_for_search" and not service.pending(state["thread_id"])
    assert model.call_count == 1 and state["assumptions"]
    request = state["hiring_request"]
    assert isinstance(request, ResearchReadyRequest)
    assert request.preferred_currency == currency
    assert ResearchReadyRequest.model_validate_json(request.model_dump_json()) == request
    assert b"secret-marker" not in TypeAdapter(AgentState).dump_json(state)


@pytest.mark.parametrize("role,place,code,target", [
    (None, "Texas", "US", "job_role"), ("Data Analyst", None, None, "location"),
    ("Software Engineer", "Springfield", "US", "location"),
    ("Data Analyst", "Paris", "ZZ", "country_code"),
])
def test_missing_or_unclear(agent, role, place, code, target):
    service, model = agent
    model.return_value = result(role, place, code)
    state = service.start(f"{role or ''} {place or ''}")
    saved = service.snapshot(state["thread_id"])
    assert saved.next == ("clarify",)
    assert saved.values["clarification_round"] == 1
    payload = saved.interrupts[0].value
    assert payload["run_id"] == state["run_id"]
    assert payload["payload"]["questions"][0]["target_field"] == target


def test_same_thread_and_history(agent):
    service, model = agent
    model.return_value = result(work_mode="remote", seniority="senior", industry="Energy",
                                preferred_currency="EUR", additional_constraints="French")
    original = service.start("Senior remote Engineer, Texas, Energy, EUR, French")
    thread = original["thread_id"]
    assert service.status(thread) == "awaiting_clarification"
    state = service.resume(thread, [answer("Mechanical Engineer")])
    assert service.status(thread) == "ready_for_search"
    assert state["thread_id"] == thread and state["run_id"] == original["run_id"]
    req = state["hiring_request"]
    assert req.job_role == "Mechanical Engineer" and req.location == "Texas"
    assert req.work_mode == "remote" and req.seniority == "senior"
    assert req.preferred_currency == "EUR" and not state["assumptions"]
    assert req.industry == "Energy" and req.additional_constraints == "French"
    assert state["clarification_history"][0].resolved and model.call_count == 1
    events = state["execution_events"]
    assert [e.sequence_number for e in events] == list(range(1, len(events)+1))
    assert [e.event_type for e in events] == [
        "run_started", "node_started", "node_completed", "ambiguity_detected",
        "clarification_requested", "run_paused", "clarification_received",
        "request_reassessed", "request_finalized", "phase_completed",
    ]
    with pytest.raises(RuntimeError):
        service.resume(thread, [answer("Mechanical Engineer")])


def test_limit_and_isolation(agent):
    service, model = agent
    first, second = [service.start("Engineer, Texas")["thread_id"] for _ in range(2)]
    state = service.resume(first, [answer("Any good engineer.")])
    assert state["clarification_round"] == 2 and service.pending(first)
    with pytest.raises(ValidationError):
        service.resume(first, [answer("Civil Engineer")])
    state = service.resume(first, [answer("Anyone", "2-job_role")])
    assert state["status"] == "unresolved" and not service.pending(first)
    assert len(state["clarification_history"]) == 2 and model.call_count == 2
    assert service.state(second)["clarification_round"] == 1
    assert not service.state(second)["clarification_history"]
    with pytest.raises(KeyError):
        service.resume("unknown", [])


@pytest.mark.parametrize("answers", [[], [answer("  ")], [answer("x", "unknown")],
                                     [answer("a"), answer("b")]])
def test_invalid_resume_preserves_checkpoint(agent, answers):
    service, _ = agent
    thread = service.start("Engineer, Texas")["thread_id"]
    with pytest.raises(ValidationError):
        service.resume(thread, answers)
    assert service.pending(thread) and not service.state(thread)["clarification_history"]


@pytest.mark.parametrize("error", [ProviderTimeoutError, ProviderRateLimitError, ProviderAuthenticationError])
def test_safe_failure(agent, error):
    service, model = agent
    model.side_effect = error("secret-marker")
    state = service.start("Engineer")
    assert state["status"] == "failed" and state["errors"] == [error.message]
    assert model.call_count == 1 and "secret-marker" not in str(state)


@pytest.mark.parametrize("recover", [True, False])
def test_format_retry(agent, recover):
    service, model = agent
    model.side_effect = [({}, None), result() if recover else (object(), None)]
    state = service.start("Engineer, Texas")
    assert model.call_count == 2 and state["warnings"]
    assert state["status"] == ("awaiting_clarification" if recover else "failed")


def test_semantic_answer_preserves_role(agent):
    service, model = agent
    model.side_effect = [result("Data Analyst", None, None), result("Developer", "Paris", "FR")]
    thread = service.start("Data Analyst")["thread_id"]
    state = service.resume(thread, [answer("In Paris please", "1-location")])
    assert state["hiring_request"].job_role == "Data Analyst"
    assert state["hiring_request"].preferred_currency == "EUR" and model.call_count == 2


def test_explicit_correction(agent):
    service, model = agent
    model.side_effect = [result(), result("Civil Engineer", "Pune", "IN", corrections=["location"])]
    thread = service.start("Engineer, Texas")["thread_id"]
    state = service.resume(thread, [answer("Civil Engineer, change the location to Pune")])
    assert state["hiring_request"].location == "Pune"
    assert state["hiring_request"].preferred_currency == "INR"


def test_experience_and_location_in_one_answer(agent):
    service, model = agent
    model.side_effect = [result("backend Python developer", None, None, seniority="senior")]
    thread = service.start("We are looking to hire a senior backend Python developer")["thread_id"]
    reply = "with FastAPI and PostgreSQL experience in Pune."
    state = service.resume(thread, [answer(reply, "1-location")])
    req = state["hiring_request"]
    assert state["status"] == "ready_for_search" and model.call_count == 1
    assert req.job_role == "backend Python developer" and req.seniority == "senior"
    assert (req.location, req.country_code, req.preferred_currency) == ("Pune", "IN", "INR")
    assert req.additional_constraints == "FastAPI and PostgreSQL experience"
    assert state["clarification_history"][0].answers[0].answer == reply


@pytest.mark.parametrize("extra,expected", [
    ("FastAPI required", "French; FastAPI required"),
    ("Kubernetes required", "French"),
])
def test_semantic_constraints_must_come_from_answer(agent, extra, expected):
    service, model = agent
    model.side_effect = [
        result("Data Analyst", None, None, additional_constraints="French"),
        result(None, "Paris", "FR", additional_constraints=extra),
    ]
    thread = service.start("Data Analyst, French")["thread_id"]
    state = service.resume(thread, [answer("Paris, FastAPI required", "1-location")])
    assert state["hiring_request"].additional_constraints == expected


def test_region_qualifies_city(agent):
    service, model = agent
    model.return_value = result("Software Engineer", "Springfield", "US")
    thread = service.start("Software Engineer, Springfield")["thread_id"]
    state = service.resume(thread, [answer("Texas", "1-location")])
    assert state["hiring_request"].location == "Springfield, Texas"


def test_final_round_can_resolve(agent):
    service, model = agent
    thread = service.start("Engineer, Texas")["thread_id"]
    service.resume(thread, [answer("Any good engineer")])
    state = service.resume(thread, [answer("Civil Engineer", "2-job_role")])
    assert state["status"] == "ready_for_search" and model.call_count == 1
    assert [item.resolved for item in state["clarification_history"]] == [False, True]


def test_missing_both(agent):
    service, model = agent
    model.return_value = result(None, None, None)
    thread = service.start("I want to hire someone technical")["thread_id"]
    state = service.resume(thread, [answer("Software Engineer"), answer("India", "1-location")])
    assert state["status"] == "ready_for_search" and model.call_count == 1
    assert state["hiring_request"].location == "India"
