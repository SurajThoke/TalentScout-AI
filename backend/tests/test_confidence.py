"""Synthetic data and mocked providers only."""
from types import SimpleNamespace as NS
from unittest.mock import patch

import pytest
from pydantic import TypeAdapter, ValidationError

from app.agent.nodes.confidence_analysis import (
    build_uncertainty, determine_outlook, evaluate_confidence, validate_confidence,
)
from app.agent.state import AgentState, create_initial_state
from app.analytics.confidence_policy import DEFAULT, Policy, grade
from app.schemas.confidence import ConfidenceSummary
from scripts.test_agent import synthetic_run
from test_analytics import CFG, NOW, PLAN, analyze, post, salary


def fixture(posts, status="completed"):
    d, rows, c, records = analyze(posts)
    state = create_initial_state("Synthetic")
    dataset = NS(postings=posts, attempts=[NS(calls=[NS(status=status)])],
                 quality=NS(borderline=0, insufficient_information=0),
                 sufficiency=NS(minimum_met=True))
    state.update(dataset=dataset, search_plan=PLAN, analysis_reference=NOW, demand_analysis=d,
                 compensation_analysis=c, normalized_salaries=rows, evidence_records=records)
    return state


def evaluate(state):
    with patch("socket.socket.connect", side_effect=AssertionError("Unexpected network access")):
        state.update(evaluate_confidence(state, CFG))
        state.update(build_uncertainty(state, CFG))
        state.update(determine_outlook(state))
        return validate_confidence(state)["confidence_summary"]


@pytest.mark.parametrize("n,level", [(0, "Low"), (14, "Low"), (15, "Medium"), (49, "Medium"), (50, "High")])
def test_count_and_neutral_outlook(n, level):
    state = fixture([post(i) for i in range(n)])
    summary = evaluate(state)
    assert summary == evaluate(state)
    count = summary.assessments["demand.total_relevant_unique"]
    assert count.available and count.level == level and count.supporting_sample_size == n
    assert count.coverage_percentage == (100 if n else None)
    assert not summary.assessments["compensation.salary"].available
    assert state["compensation_analysis"].median is None
    o = summary.outlook
    assert o.level == "Competitive" and o.provisional and o.confidence == "Low"
    assert o.missing_indicators and o.observed_indicators == {"total_relevant_unique": n}
    assert (str(n) in o.reason if n else "Insufficient" in o.reason)
    data = summary.model_dump()
    data["outlook"]["level"] = "Hard to fill"
    with pytest.raises(ValidationError):
        ConfidenceSummary.model_validate(data)


@pytest.mark.parametrize("values", [dict(sample=(10, 10)), dict(coverage=(101, 102)),
                                    dict(salary=(-1, 2)), dict(finding=(0, 15)),
                                    dict(extensive_truncation=0)])
def test_policy(values):
    with pytest.raises(ValidationError):
        Policy(**values)


@pytest.mark.parametrize("known,expected", [(49, "Low"), (50, "Medium"), (79, "Medium"), (80, "High")])
def test_employer_and_date_coverage(known, expected):
    state = fixture([post(i, company_name="Example" if i < known else None,
                          published_at=NOW if i < known else None) for i in range(100)])
    summary = evaluate(state)
    for name in ("unique_employers", "employer_rankings", "freshness"):
        metric = summary.assessments["demand." + name]
        assert metric.level == expected and metric.coverage_percentage == known
        assert metric.supporting_sample_size == known
    assert summary.outlook.observed_indicators["last_7_days"] == known
    assert summary.assessments["demand.total_relevant_unique"].level == "High"


def test_partial_search():
    state = fixture([post(i) for i in range(60)], "partial")
    item = evaluate(state).assessments["demand.total_relevant_unique"]
    assert item.base_level == "High" and item.level == "Medium"
    assert any("partial" in r for r in item.downgrade_reasons)


@pytest.mark.parametrize("usable,expected", [(19, "Low"), (20, "Medium"), (49, "Medium"), (50, "High")])
def test_salary_coverage(usable, expected):
    state = fixture([post(i, salary=salary(source="employer-disclosed" if i < usable else "provider-estimated"))
                     for i in range(100)])
    metrics = evaluate(state).assessments
    primary = metrics["compensation.salary"]
    assert primary.level == expected and primary.supporting_sample_size == usable
    assert primary.coverage_percentage == usable
    assert metrics["compensation.estimate"].level == "Medium"


def test_salary_quality():
    state = fixture([post(i, salary=salary(period="monthly")) for i in range(50)]
                    + [post(51, salary=salary(currency="USD")), post(52, salary=salary(source="unknown"))])
    summary = evaluate(state)
    primary = summary.assessments["compensation.salary"]
    assert primary.base_level == "High" and primary.level == "Medium"
    assert any("annualization" in r for r in primary.downgrade_reasons)
    assert all(any(word in note for note in primary.limitations) for word in ("unknown", "currency"))
    assert summary.assessments["demand.total_relevant_unique"].level == "High"


@pytest.mark.parametrize("change", ["unknown", "duplicate", "count", "denominator", "value", "dimension", "missing"])
def test_invalid_ledger_isolated(change):
    state = fixture([post(i, company_name="Example") for i in range(60)])
    rows = state["evidence_records"]
    record = next(r for r in rows if r.metric_id == "demand.unique_employers")
    if change == "missing":
        rows.remove(record)
    elif change == "unknown":
        record.supporting_posting_ids[0] = "invented"
    elif change == "duplicate":
        record.supporting_posting_ids[0] = record.supporting_posting_ids[1]
    elif change == "count":
        record.supporting_count -= 1
    elif change == "denominator":
        record.eligible_count = 0
    elif change == "value":
        record.computed_value = 999
    else:
        record.metric_id = "salary.fake"
    summary = evaluate(state)
    assert state["confidence_warnings"]
    assert summary.assessments["demand.unique_employers"].level == "Low"
    assert summary.assessments["demand.employer_rankings"].level == "High"
    assert "unique_employers" not in summary.outlook.observed_indicators


def test_graph_replay_and_skill_support():
    state = synthetic_run(60)
    summary = state["confidence_summary"]
    assert summary.assessments["skills.dataset_coverage"].level == "High"
    assert summary.assessments["skills.mentioned.JavaScript"].level == "High"
    kinds = [e.event_type for e in state["execution_events"]]
    assert kinds.index("skill_analysis_completed") < kinds.index("confidence_assessment_started")
    assert kinds[-1] == "confidence_analysis_completed" and state["final_brief"] is None
    assert not state["confidence_warnings"]
    adapter = TypeAdapter(AgentState)
    assert adapter.validate_json(adapter.dump_json(state)) == state
    assert evaluate(state) == summary
    assert [grade(n, DEFAULT.finding) for n in (4, 5, 14, 15)] == ["Low", "Medium", "Medium", "High"]
    record = next(r for r in state["evidence_records"] if r.metric_id == "skills.mentioned.JavaScript")
    record.references[0].excerpt = "invented"
    damaged = evaluate(state)
    assert damaged.assessments["skills.mentioned.JavaScript"].level == "Low"
    assert damaged.assessments["skills.mentioned.Docker"].level == "High"


def test_unprocessed_parent_cap():
    state = synthetic_run(60, skill_calls=1, skill_batch_size=15, skill_output_tokens=10000)
    metrics = state["confidence_assessments"]
    assert metrics["skills.dataset_coverage"].coverage_percentage == 25
    skill = metrics["skills.mentioned.JavaScript"]
    assert skill.base_level == "High" and skill.level == "Low"
    assert metrics["demand.total_relevant_unique"].level == "High"
    assert len(state["skill_analysis"].unprocessed_ids) == 45


def test_failed_skill_batches():
    state = synthetic_run(5, lambda _: dict(parsed=None, raw=None), skill_calls=1)
    metric = state["confidence_assessments"]["skills.dataset_coverage"]
    assert metric.level == "Low" and not metric.available
    assert any("batch" in note for note in metric.limitations)
    assert state["hiring_outlook"].provisional


def test_description_eligibility_truncation_and_rare_mention():
    from app.analytics import batch_planner, skills
    from app.schemas.analysis import BatchAnalysisResult, SkillExtraction
    from app.schemas.skill_extraction import ExtractedSkill

    posts = [post(i, description="Python required. " * 10 if i < 50 else None) for i in range(100)]
    state = fixture(posts)
    plan = batch_planner.plan(posts, CFG.model_copy(update={"skill_chars": 50}))
    mention = ExtractedSkill(name="Python", category="language", requirement="required", excerpt="Python required.")
    ids = list(plan["rows"])
    batch = BatchAnalysisResult(batch_id="fixture", posting_ids=ids, successful_ids=ids, failed_ids=[],
                                extraction_results={pid: SkillExtraction(mentions=[mention] if i < 3 else [])
                                                    for i, pid in enumerate(ids)})
    analysis = skills.aggregate(plan, [batch])
    state.update(skill_analysis=analysis, skill_plan=plan, batch_results=[batch])
    state["evidence_records"].extend(skills.evidence(posts, analysis))
    metrics = evaluate(state).assessments
    parent = metrics["skills.dataset_coverage"]
    assert parent.coverage_percentage == 50 and analysis.extraction_coverage == 100
    assert parent.level == "Medium" and any("shortened" in r for r in parent.downgrade_reasons)
    assert metrics["skills.mentioned.Python"].level == "Low"
    assert not state["confidence_warnings"]


def test_invalid_percentage_and_custom_policy():
    state = fixture([post(i, salary=salary()) for i in range(20)])
    record = next(r for r in state["evidence_records"] if r.metric_id == "salary.usable_percentage")
    record.computed_value = 101
    assert evaluate(state).assessments["compensation.salary"].level == "Low"
    assert state["confidence_warnings"]
    cfg = CFG.model_copy(update={"confidence_policy": Policy(sample=(5, 20), version="test")})
    result = evaluate_confidence(state, cfg)
    assert result["confidence_assessments"]["demand.total_relevant_unique"].level == "High"
    assert result["confidence_policy_version"] == "test"
