"""Synthetic Phase 10 runs. No provider access."""
from unittest.mock import Mock, patch

import pytest
from langgraph.graph import START, StateGraph
from pydantic import TypeAdapter

from app.agent.nodes import report
from app.agent.state import AgentState
from app.config import Settings
from app.providers.errors import ProviderAuthenticationError, ProviderRateLimitError, ProviderTimeoutError
from app.schemas import ClarificationExchange, MarketBrief, ResearchReadyRequest
from app.services import quality, report_context, report_export, report_generation
from scripts.test_agent import synthetic_run
from test_confidence import fixture, evaluate

CFG = Settings(_env_file=None, reports_enabled=True)


@pytest.fixture(scope="module")
def sample():
    with patch("socket.socket.connect", side_effect=AssertionError("network")):
        return synthetic_run(12, demo_pay=True, reports_enabled=True, report_llm=False)


def run(state, replies=(), **settings):
    cfg = CFG.model_copy(update=settings)
    graph = StateGraph(AgentState)
    report.attach(graph, START, cfg)
    model = Mock()
    model.with_structured_output.return_value = model
    model.invoke.side_effect = replies
    with patch("app.providers.gemini.create_model", return_value=model) as factory:
        output = graph.compile().invoke(state)
        assert factory.call_count == output["report"]["calls"] == model.invoke.call_count
        assert all(call.args[0].llm_max_retries == 0 for call in factory.call_args_list)
    return output


def valid(state):
    context = report_context.build(state, CFG)
    options = context["choices"]
    data = dict(summary="For {scope}, {volume}. {finding}.", recommended_title=options["title"],
                salary_reference=options["salary_reference"], priority_skills=options["priority_skills"],
                title_reason="Align with observed wording.", salary_reason="Check local scope.",
                skills_reason="Discuss preferences separately.")
    for section, key in context["sections"].items():
        data[section] = dict(metric_id=key, text="Interpret this sample cautiously.",
                             evidence_ids=list(context["metrics"][key]["evidence"])[:1])
    return data


def test_full_graph(sample):
    b = sample["final_brief"]
    assert sample["verification_result"].publication_eligible
    assert b.generation.calls == 0 and b.generation.method == "Deterministic fallback"
    kinds = [x.event_type for x in sample["execution_events"]]
    assert kinds.index("confidence_analysis_completed") < kinds.index("report_context_prepared")
    assert kinds.index("report_generation_completed") < kinds.index("verification_started")
    assert kinds.index("report_publication_approved") < kinds.index("json_export_generated")
    assert b.demand == sample["demand_analysis"] and b.compensation == sample["compensation_analysis"]
    assert b.confidence == sample["confidence_assessments"] and b.skills == sample["skill_analysis"]
    assert b.hiring_outlook == sample["hiring_outlook"] and b.hiring_outlook.provisional
    assert b.run_notes.search_attempts == sample["search_attempts"]
    assert report_generation.assemble(sample, CFG) == sample["candidate_brief"]
    assert b.verification == sample["verification_result"]
    assert TypeAdapter(AgentState).validate_json(TypeAdapter(AgentState).dump_json(sample))["final_brief"] == b
    title, pay, skills = b.recommendations.items
    assert title.value == "Python Developer" and title.supporting_count == 12
    assert (pay.value.minimum, pay.value.maximum) == b.compensation.middle_50
    assert pay.supporting_count == 12 and skills.value == ["JavaScript", "Docker"]
    assert b.skills.frequencies[1].classification_counts["preferred"] == 8


def test_context_and_exports(sample, tmp_path):
    history = ClarificationExchange(questions=[dict(question_id="a", question="Where?", target_field="location")],
                                    answers=[dict(question_id="a", answer="Bengaluru")], round_number=1, resolved=True)
    state = dict(sample, original_input="Café <script> [click](javascript:alert) api_key=hidden https://u:p@host/",
                 assumptions=["token=hidden"], clarification_history=[history], run_id="../../outside")
    context = report_context.build(state, CFG)
    encoded = report_context.encode(context)
    assert "hidden" not in encoded and "description\"" not in encoded and "JavaScript required." not in encoded
    assert context["limitations"] == [x.description for x in sample["confidence_limitations"]]
    b = report_generation.assemble(state, CFG)
    assert b.run_notes.clarification_history == [history]
    with pytest.raises(ValueError):
        list(report_export.save(b, tmp_path))
    from app.agent.nodes.verification import verify_brief, finalize_verified_brief
    state.update(candidate_brief=b, verification_result=None, initial_verification=None)
    state.update(verify_brief(state, CFG))
    b = finalize_verified_brief(state)["final_brief"]
    paths = list(report_export.save(b, tmp_path))
    assert all(p.parent == tmp_path for p in paths)
    data, md = [p.read_text(encoding="utf8") for p in paths]
    assert MarketBrief.model_validate_json(data) == b and "Café" in md
    assert "hidden" not in data + md and "u:p@" not in data + md and "<script>" not in md
    assert "[click](" not in md and "755,000" in md and "727,500" in md
    assert md.count("## Hiring outlook") == 1 and "Provisional fallback" in md
    assert [l for l in md.splitlines() if l.startswith("## ")] == ["## " + s for s in (
        "Executive summary", "Hiring demand", "Compensation intelligence", "Skill intelligence",
        "Hiring recommendations", "Hiring outlook", "Evidence and confidence", "Research run notes",
        "Assumptions and limitations")]


@pytest.mark.parametrize("key,value", [
    ("summary", "Only one."), ("summary", "For {scope}, {volume}. {finding} grew 23%."),
    ("priority_skills", ["Unknown"]), ("recommended_title", "Director"),
    ("salary_reference", "compensation.estimate"), ("demand.employer", "Fake"),
    ("skills.evidence_ids", ["fake"]), ("compensation.metric_id", "fake"), ("skills", None)])
def test_reject(sample, key, value):
    raw = valid(sample)
    if "." in key:
        section, field = key.split(".")
        raw[section][field] = value
    else:
        raw[key] = value
    with pytest.raises(ValueError):
        report_generation.validate(raw, report_context.build(sample, CFG))


@pytest.mark.parametrize("invalid", [False, True])
def test_success(sample, invalid):
    raw = Mock(usage_metadata={"total_tokens": 75}, response_metadata={})
    result = run(sample, ([{}] if invalid else []) + [dict(parsed=valid(sample), raw=raw)])
    b = result["final_brief"]
    assert b.generation.method == "LLM-assisted" and b.generation.usage[-1].total_tokens == 75
    assert b.generation.corrections == int(invalid) and b.generation.calls == 1 + int(invalid)
    assert b.hiring_outlook == sample["hiring_outlook"]
    assert "Interpret this sample cautiously" in b.insights.demand[0].text


@pytest.mark.parametrize("error", [ProviderAuthenticationError, ProviderRateLimitError, ProviderTimeoutError])
def test_permanent_or_timeout(sample, error):
    g = run(sample, [error()])["final_brief"].generation
    assert g.calls == 1 and g.fallback_reason == error.category and g.corrections == 0


def test_budgets(sample):
    for option in (dict(report_llm=False), dict(report_call_budget=0), dict(report_context_bytes=1)):
        assert run(sample, **option)["report"]["calls"] == 0
    bad = run(sample, [dict(parsed=None, raw=None), {}])["final_brief"].generation
    assert bad.calls == 2 and bad.corrections == 1 and len(bad.errors) == 2 and bad.fallback_reason


def test_empty():
    state = fixture([])
    evaluate(state)
    state.update(hiring_request=ResearchReadyRequest(original_request="Synthetic", job_role="Python Engineer",
                 location="Bangalore", country_code="IN"), data_quality=quality.report(state))
    state["dataset"] = None
    b = run(state)["final_brief"]
    assert b.generation.calls == 0 and b.compensation.median is None and b.skills is None
    assert b.hiring_outlook.provisional and "insufficient" in b.summary
    assert [r.status for r in b.recommendations.items] == ["unvalidated", "unavailable", "unavailable"]


def test_thin_sample():
    b = synthetic_run(4, demo_pay=True, reports_enabled=True, report_llm=False)["final_brief"]
    assert b.compensation.median and b.recommendations.salary_band is None


def test_partial_skills():
    b = synthetic_run(12, skill_batch_size=6, skill_calls=1, reports_enabled=True, report_llm=False)["final_brief"]
    assert b.skills.successfully_analysed == 6 and b.skills.dataset_coverage == 50
    top = b.skills.frequencies[0]
    assert top.percentage == 100 and top.dataset_percentage == 50
    assert b.compensation.median is None and b.recommendations.salary_band is None


def test_failed_skills():
    def fail(prompt):
        raise ProviderRateLimitError()
    b = synthetic_run(8, respond=fail, demo_pay=True, reports_enabled=True, report_llm=False)["final_brief"]
    assert b.skills.successfully_analysed == 0 and b.recommendations.priority_skills == []
    assert b.recommendations.salary_band and b.demand.total_relevant_unique == 8
