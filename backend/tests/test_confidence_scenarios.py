"""Run with python -m pytest tests/test_confidence_scenarios.py -v -s."""
import json

import pytest

from app.analytics import batch_planner, skills
from app.analytics.confidence_policy import DEFAULT, grade, weaker
from app.schemas.analysis import BatchAnalysisResult, SkillExtraction
from app.schemas.skill_extraction import ExtractedSkill
from test_analytics import CFG, NOW, post, salary
from test_confidence import evaluate, fixture


def scenario(total, disclosed=0, estimated=0, analysed=0, eligible=0):
    posts, results = [], {}
    for i in range(total):
        pay = None
        if i < disclosed + estimated:
            source = "employer-disclosed" if i < disclosed else "provider-estimated"
            pay = salary(780000, 900000, source=source)
        mentions = [
            ExtractedSkill(name=name, requirement="required", category=category, excerpt=f"{name} required.")
            for name, category, limit in (("Python", "language", 40), ("Kubernetes", "devops", 3))
            if i < limit
        ]
        description = " ".join(m.excerpt for m in mentions) or "Join the team."
        job = post(i, company_name=f"Firm {i}" if i < 95 else None,
                   published_at=NOW if i < 90 else None, salary=pay,
                   description=description if i < eligible else None)
        posts.append(job)
        if i < analysed:
            results[job.posting_id] = SkillExtraction(mentions=mentions)
    state = fixture(posts)
    plan = batch_planner.plan(posts, CFG)
    batches = []
    for key, group in plan["initial"].items():
        ids = [pid for pid in group if pid in results]
        if ids:
            batches.append(BatchAnalysisResult(batch_id=key, posting_ids=ids, successful_ids=ids,
                           failed_ids=[], extraction_results={pid: results[pid] for pid in ids}))
    analysis = skills.aggregate(plan, batches)
    state.update(skill_analysis=analysis, skill_plan=plan, batch_results=batches)
    state["evidence_records"].extend(skills.evidence(posts, analysis))
    summary = evaluate(state)
    assert not state["confidence_warnings"]
    return state, summary


def test_strong_evidence():
    _, summary = scenario(100, disclosed=60, analysed=95, eligible=95)
    for key, count in (("demand.total_relevant_unique", 100), ("demand.employer_rankings", 95),
                       ("demand.freshness", 90), ("compensation.salary", 60), ("skills.dataset_coverage", 95)):
        item = summary.assessments[key]
        print(key, item.supporting_sample_size, item.base_level, item.level)
        assert item.supporting_sample_size == count and item.base_level == item.level == "High"
    assert summary.outlook.confidence == "Low" and summary.outlook.provisional


def test_salary_sources():
    state, summary = scenario(100, disclosed=12, estimated=48)
    c = state["compensation_analysis"]
    item = summary.assessments["compensation.salary"]
    print(c.availability_percentage, c.usable_percentage, c.provider_estimated, c.missing_salary, item.level)
    assert (c.availability_percentage, c.usable_percentage, c.provider_estimated, c.missing_salary) == (60, 12, 48, 40)
    assert item.supporting_sample_size == 12 and item.level == "Low"


def test_partial_skill_support():
    state, summary = scenario(100, analysed=60, eligible=100)
    parent = summary.assessments["skills.dataset_coverage"]
    assert parent.coverage_percentage == 60 and parent.level == "Medium"
    assert len(state["skill_analysis"].unprocessed_ids) == 40
    for name, count, base, final in (("Python", 40, "High", "Medium"), ("Kubernetes", 3, "Low", "Low")):
        item = summary.assessments["skills.mentioned." + name]
        frequency = next(f for f in state["skill_analysis"].frequencies if f.canonical_name == name)
        print(name, frequency.percentage, item.base_level, item.level)
        assert frequency.percentage == item.coverage_percentage == 100 * count / 60
        assert (item.base_level, item.level) == (base, final)


def test_empty_evidence():
    state, summary = scenario(0)
    o = summary.outlook
    metrics = summary.assessments
    assert all(item.level == "Low" and item.coverage_percentage is None for item in metrics.values())
    assert state["compensation_analysis"].median is None
    assert o.level == "Competitive" and o.provisional and o.confidence == "Low"
    assert "Insufficient evidence" in o.reason
    print(json.dumps(dict(relevant_postings=state["demand_analysis"].total_relevant_unique,
                          demand_confidence=metrics["demand.total_relevant_unique"].level,
                          compensation_confidence=metrics["compensation.salary"].level,
                          skill_confidence=metrics["skills.dataset_coverage"].level,
                          median_salary=state["compensation_analysis"].median, hiring_outlook=o.level,
                          outlook_confidence=o.confidence, is_provisional_fallback=o.provisional, reason=o.reason)))


@pytest.mark.parametrize("count,total,rate,expected", [
    (14, 14, 100, "Low"), (15, 75, 20, "Medium"), (49, 49, 100, "Medium"),
    (50, 102, 49, "Medium"), (50, 100, 50, "High"), (100, 1000, 10, "Low"),
])
def test_salary_boundaries(count, total, rate, expected):
    # Exact policy inputs plus an integer posting population for the end-to-end calculation.
    assert weaker(grade(count, DEFAULT.sample), grade(rate, DEFAULT.salary)) == expected
    _, summary = scenario(total, disclosed=count)
    item = summary.assessments["compensation.salary"]
    print(count, total, item.coverage_percentage, item.level)
    assert round(item.coverage_percentage) == rate and item.level == expected


def test_inspector_snapshot():
    state, summary = scenario(142, disclosed=32)
    item = summary.assessments["compensation.salary"]
    assert state["compensation_analysis"].median == 840000
    assert round(item.coverage_percentage, 1) == 22.5 and item.level == "Medium"
