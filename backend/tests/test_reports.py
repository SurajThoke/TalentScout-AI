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
    data = dict(summary_caveat="This sample may omit some openings.", recommended_title=options["title"],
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


@pytest.mark.parametrize("cold_cache", [False, True])
def test_groq_structured_synthesis_and_verification(sample, cold_cache):
    import json
    from app.providers import llm

    cfg = Settings(_env_file=None, llm_provider="groq", groq_api_key="offline", reports_enabled=True)
    context = report_context.build(sample, cfg)
    assert set(context["metrics"]) == set(context["sections"].values())
    model = llm.create_model(cfg)
    answer = {"choices": [{"message": {"role": "assistant", "content": json.dumps(valid(sample))},
                           "finish_reason": "stop"}], "usage": {"prompt_tokens": 900,
                           "completion_tokens": 200, "total_tokens": 1100}}
    graph = StateGraph(AgentState)
    report.attach(graph, START, cfg)
    # Exercise both branches without downloading a tokenizer in offline CI.
    tokenizer = Mock()
    tokenizer.encode_ordinary.side_effect = lambda body: body.encode()[::2]
    with patch("socket.socket.connect", side_effect=AssertionError("network")), \
         patch.object(llm, "encoding", return_value=None if cold_cache else tokenizer), \
         patch.object(llm, "create_model", return_value=model), \
         patch.object(model.client, "create", return_value=answer) as send:
        result = graph.compile().invoke(sample)
    assert result["publication_eligible"] and result["verification_result"].failed == 0
    if cold_cache:
        send.assert_not_called()
        assert result["final_brief"].generation.method == "Deterministic fallback"
        return
    assert result["final_brief"].generation.method == "LLM-assisted"
    assert send.call_count == 1
    assert send.call_args.kwargs["response_format"]["type"] == "json_schema"
    assert model._budget.history[-1][1] == 1100


def test_market_display_and_confidence(sample):
    from app.services.brief_templates import market
    assert market("Bangalore, India", "IN") == "Bangalore, India"
    assert market("Bangalore, IN", "IN") == "Bangalore, IN"
    assert market("Austin, Texas", "US") == "Austin, Texas, US"
    brief = sample["final_brief"]
    assert [row.title for row in brief.insights.skills[1:]] == [r.canonical_name for r in brief.skills.frequencies]
    assert "title distribution" in brief.recommendations.items[0].limitations[0]
    assert "weakest rating" in brief.recommendations.items[2].limitations[0]


def test_all_skills_exported_beyond_top_ten():
    from app.services.normalization import normalize

    def descriptions(rows, country):
        for row in rows:
            row["description"] = f"Tool{row['id']} required."
        return normalize(rows, country)

    with patch("app.services.normalization.normalize", descriptions):
        state = synthetic_run(12, reports_enabled=True, report_llm=False)
    brief = state["final_brief"]
    assert state["publication_eligible"]
    assert len(brief.skills.frequencies) == 12
    md = report_export.markdown(brief)
    assert "SYNTHETIC ONLY" in md and "The Adzuna API" not in md
    for item in brief.skills.frequencies:
        assert f"| {item.canonical_name} |" in md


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
    assert "The Adzuna API (https://www.adzuna.co.uk/)" in data
    assert md.count("[The Adzuna API](https://www.adzuna.co.uk/)") == 1
    assert "hidden" not in data + md and "u:p@" not in data + md and "<script>" not in md
    assert "[click](" not in md and "755,000" in md and "727,500" in md
    assert md.count("## Hiring outlook") == 1 and "Provisional fallback" in md
    assert [l for l in md.splitlines() if l.startswith("## ")] == ["## " + s for s in (
        "Executive summary", "Hiring demand", "Compensation intelligence", "Skill intelligence",
        "Hiring recommendations", "Hiring outlook", "Evidence and confidence", "Research run notes",
        "Assumptions and limitations")]


@pytest.mark.parametrize("key,value", [
    ("summary_caveat", "Two sentences. Too many."), ("summary_caveat", "The sample grew 23%."),
    ("summary_caveat", "For {scope}, {volume}."),  # missing finding
    ("summary_caveat", "{scope} {scope} {volume} {finding}."),  # duplicated scope
    ("summary_caveat", "For {{ scope }}, {Volume}. {finding}."),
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
    assert b.summary.startswith("For Python Developer in Bangalore, IN, the sample contains 12 unique relevant postings.")
    assert b.summary.endswith("This sample may omit some openings.")
    assert b.summary.count("755,000") == 1 and "{" not in b.summary


@pytest.mark.parametrize("template,counts", [
    ("For {scope}, {volume}.", "scope=1, volume=1, finding=0"),
    ("For {scope}, {volume} {volume}. {finding}.", "scope=1, volume=2, finding=1"),
    ("For {Scope}, { volume }. {finding}.", "scope=0, volume=0, finding=1"),
])
def test_summary_correction(sample, template, counts):
    bad = dict(valid(sample), summary_caveat=template)
    with patch("app.providers.llm.invoke", wraps=report.llm.invoke) as invoke:
        result = run(sample, [dict(parsed=bad, raw=None), dict(parsed=valid(sample), raw=None)])
    correction = invoke.call_args_list[1].args[2]
    assert counts in correction and "Remove all placeholders" in correction
    brief = result["final_brief"]
    assert brief.generation.method == "LLM-assisted"
    assert (brief.generation.calls, brief.generation.corrections) == (2, 1)
    assert brief.verification.publication_eligible and brief.verification.failed == 0
    assert template not in brief.summary


def test_summary_correction_exhausted(sample):
    bad = dict(valid(sample), summary_caveat="{volume} {volume}.")
    result = run(sample, [dict(parsed=bad, raw=None)] * 2)
    brief = result["final_brief"]
    assert brief.generation.method == "Deterministic fallback"
    assert brief.generation.calls == 2 and brief.generation.corrections == 1
    assert brief.verification.publication_eligible and "{" not in brief.summary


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
