"""Small, synthetic evidence cases. No network."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.schemas import JobPosting, ResearchReadyRequest, SearchPlan
from app.schemas.preparation import Observation
from app.services.deduplication import resolve
from app.services.relevance import assess

CFG = Settings(_env_file=None)
TITLE = "Python Developer"
DESCRIPTION = "Build reliable Python data services using Django and FastAPI with a distributed engineering team supporting customers across multiple regions"
MARKET = dict(location="Bangalore", country_code="IN")


def posting(key="1", **fields):
    return JobPosting(**{**MARKET, "posting_id": key, "provider": "test", "title": TITLE,
                         "company_name": "Example", "description": DESCRIPTION,
                         "retrieved_at": "2026-01-01T00:00:00Z", **fields})


def pair(a, b):
    obs = [Observation(posting=p, attempt=i, call=i+1) for i, p in enumerate([a, b])]
    result = resolve(obs, .9)
    assert result == resolve(obs[::-1], .9) == resolve(obs, .9)
    assert not resolve(result[0], .9)[1]
    return result


@pytest.mark.parametrize("a,b,method", [
    (posting(provider_job_id="x"), posting("2", provider_job_id="x", description=None), "identity"),
    (posting(source_url="https://EXAMPLE.org/job?id=2&utm_medium=email"),
     posting("2", source_url="https://example.org/job?id=2", description=None), "url"),
    (posting(), posting("2", description=DESCRIPTION.upper()+"!"), "fingerprint"),
    (posting(), posting("2", description=DESCRIPTION+" worldwide"), "near"),
    (posting(), posting("2", description="Build embedded systems"), None),
    (posting(company_name=None), posting("2", company_name=None), None),
    (posting(source_url="https://example.org/job?id=1", description=None),
     posting("2", source_url="https://example.org/job?id=2", description=None), None),
    (posting(), posting("2", location="Delhi"), None),
])
def test_layers(a, b, method):
    rows, duplicates = pair(a, b)
    assert len(rows) == (1 if method else 2)
    assert [d.method for d in duplicates] == ([method] if method else [])


def test_transitive_identity():
    url = "https://example.org/jobs/10"
    rows = [posting(provider_job_id="abc"), posting("2", source_url=url),
            posting("3", provider_job_id="abc", source_url=url, description=None)]
    unique, duplicates = resolve([Observation(posting=p, attempt=0, call=1) for p in rows], .9)
    assert len(unique) == 1 and len(duplicates) == 2


def test_conflicting_values():
    rows, duplicates = pair(posting(salary=dict(minimum=1)), posting(salary=dict(minimum=3, maximum=5)))
    assert rows[0].posting.salary.minimum == 3
    assert "Salary differs" in duplicates[0].explanation


def review(p, **criteria):
    req = ResearchReadyRequest(original_request=TITLE, job_role=TITLE, **MARKET, **criteria)
    plan = SearchPlan(primary_title=TITLE, alternative_titles=["Python Engineer"], **MARKET,
                      max_age_days=30, target_postings=2, min_relevant_postings=1, strategy="Test", **criteria)
    return assess(p, req, plan, CFG)


@pytest.mark.parametrize("mode", ["hybrid", "remote", "onsite"])
def test_required_mode_needs_confirmation(mode):
    criteria = dict(work_mode=mode, required_skills=["FastAPI", "Django"])
    unknown = review(posting(), **criteria)
    assert unknown.score > CFG.relevance_threshold
    assert unknown.classification == "borderline" and unknown.review_required
    assert unknown.unknown == ["work_mode"] and not unknown.hard_exclusion
    assert review(posting(work_mode=mode), **criteria).classification == "relevant"


def test_country_qualified_locality(monkeypatch):
    monkeypatch.setitem(MARKET, "location", "Bangalore, India")
    assert review(posting(location="Bengaluru, Karnataka")).classification == "relevant"
    assert review(posting(location="Pune, Maharashtra")).classification != "relevant"
    assert review(posting(location="Bangalore", country_code="US")).hard_exclusion
    assert review(posting(location="Bangalore", country_code=None)).classification != "relevant"
    monkeypatch.setitem(MARKET, "location", "Bangalore, Karnataka, India")
    assert review(posting(location="Bangalore")).classification != "relevant"


def test_applicability():
    a = review(posting(location="Bengaluru", description=None))
    assert a.score == 100 and a.applicable == ["title", "location"]
    assert review(posting(title="Python Engineer")).classification == "relevant"
    assert review(posting(), additional_constraints="Fast API").scores["skills"] == 100
    assert review(posting(description=None), additional_constraints="Django").classification == "insufficient_information"
    assert review(posting(), required_skills=["Elixir"]).classification == "borderline"
    assert review(posting(), work_mode="remote").unknown == ["work_mode"]
    assert review(posting(location=None)).unknown == ["location"]
    assert review(posting(title="Developer")).classification == "borderline"


@pytest.mark.parametrize("fields,requirements", [
    (dict(country_code="US"), {}), (dict(title="Sales Manager"), {}),
    (dict(seniority="intern"), dict(seniority="senior")),
    (dict(work_mode="onsite"), dict(work_mode="remote")),
    (dict(published_at="2025-01-01T00:00:00Z"), {}),
])
def test_hard(fields, requirements):
    a = review(posting(**fields), **requirements)
    assert a.classification == "irrelevant" and a.hard_exclusion
    if "work_mode" in fields:
        assert a.score > 70


@pytest.mark.parametrize("settings", [dict(max_search_retries=3), dict(borderline_threshold=70),
                                      dict(max_http_requests=0), dict(near_duplicate_threshold=1.01)])
def test_limits(settings):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **settings)
