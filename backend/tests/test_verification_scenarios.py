"""Exact Phase 11 acceptance scenarios, all synthetic and socket-blocked."""
import json
from unittest.mock import patch

import pytest

from app.agent.nodes.verification import correct_brief, verify_brief
from app.services.normalization import normalize
from app.verification.engine import verify
from app.verification.policy import risky
from scripts.test_agent import synthetic_run
from test_reports import CFG


@pytest.fixture(autouse=True)
def offline():
    with patch("socket.socket.connect", side_effect=AssertionError("unexpected network")):
        yield


def research(n):
    def fixture(rows, country):
        jobs, warnings = normalize(rows, country)
        for job, raw in zip(jobs, rows):
            i = int(raw["id"])
            job.posting_id = f"JOB-{i+1:03}"
            if n == 5:
                job.salary.minimum = job.salary.maximum = (6+i)*100000
            if n == 80:
                job.description = ("Python preferred. " if i < 60 else "") + ("SQL required." if i < 65 else "Other work.")
        return jobs, warnings

    def extract(prompt):
        data = json.loads(prompt[-1][1])
        for row in data["postings"]:
            text = row.pop("description")
            row.pop("title")
            row.update(status="ok", skills=[
                dict(name=name, requirement=req, category="language", excerpt=f"{name} {req}.")
                for name, req in [("Python", "preferred"), ("SQL", "required")] if name in text])
        return dict(parsed=data, raw=None)

    with patch("app.services.normalization.normalize", side_effect=fixture):
        state = synthetic_run(n, respond=extract, reports_enabled=True, report_llm=False, demo_pay=n == 5)
    assert state["publication_eligible"]
    return state


def repair(state, key, reported, expected):
    state.update(verification_result=None, initial_verification=None)
    state.update(verify_brief(state, CFG))
    result = state["verification_result"]
    check = next(c for c in result.checks if c.claim_id == key)
    assert (check.reported, check.expected) == (reported, expected)
    assert check.status == "failed" and not result.publication_eligible
    state.update(correct_brief(state, CFG))
    state.update(verify_brief(state, CFG))
    assert state["verification_result"].publication_eligible
    assert key in state["verification_result"].history[0].corrected_ids
    return state["candidate_brief"]


def test_count_difference_23():
    state = research(142)
    state["candidate_brief"].demand.total_relevant_unique = 165
    fixed = repair(state, "demand.total_relevant_unique", 165, 142)
    assert fixed.demand.total_relevant_unique == 142


def test_five_annual_disclosures():
    state = research(5)
    state["candidate_brief"].compensation.median = 1200000.
    fixed = repair(state, "compensation.median", 1200000, 800000)
    assert fixed.compensation.currency == "INR"
    assert fixed.compensation.middle_50 == (700000, 900000)
    assert fixed.compensation.median == 800000
    assert fixed.confidence["compensation.salary"].level == "Low"


def test_skill_denominator_and_market_claims():
    state = research(80)
    brief = state["candidate_brief"]
    assert brief.skills.successfully_analysed == 80
    rows = {row.canonical_name: row for row in brief.skills.frequencies}
    assert rows["SQL"].supporting_count == 65
    python = rows["Python"]
    assert (python.supporting_count, python.percentage) == (60, 75)
    assert python.classification_counts["required"] == 0
    python.percentage = 90.
    assert "skills.frequencies.Python" in verify(state, brief, CFG).invalid_claim_ids
    assert all(risky(text) for text in [
        "Python is mandatory in all 60 postings", "Demand increased by 30% this year",
        "Python developers are scarce", "This salary guarantees successful hiring"])
    assert not risky("Candidate availability remains unknown")


def test_fabricated_posting():
    state = research(5)
    brief = state["candidate_brief"]
    cited = brief.insights.demand[0].evidence_ids
    record = next(r for r in brief.evidence if r.evidence_id in cited)
    assert sorted(record.supporting_posting_ids) == [f"JOB-{i:03}" for i in range(1, 6)]
    record.supporting_posting_ids[0] = "JOB-999"
    result = verify(state, brief, CFG)
    assert result.status == "failed" and not result.publication_eligible
    issue = next(i for i in result.issues if i.posting_id == "JOB-999")
    assert issue.severity == "critical" and issue.description.startswith("Invalid evidence reference")
    assert record.supporting_posting_ids[0] == "JOB-999"
