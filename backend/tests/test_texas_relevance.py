"""Deterministic geography and title checks. No provider traffic."""
import pytest
from pydantic import ValidationError

from app.agent.nodes.planning import SoftwareProposal, validate_plan
from app.config import Settings
from app.schemas import ResearchReadyRequest, SearchPlan
from app.services.normalization import normalize
from app.services.relevance import assess

CFG = Settings(_env_file=None)
ROLE = "Software Engineer"
REQ = ResearchReadyRequest(original_request="Engineer in Texas", job_role=ROLE,
                           location="Texas", country_code="US", preferred_currency="USD")
PLAN = SearchPlan(primary_title=ROLE, location="Texas", country_code="US", preferred_currency="USD",
                  target_postings=25, min_relevant_postings=15, max_age_days=30, strategy="Exact title")


def evaluate(display, title=ROLE, area=None, country="US", region="Texas", **preferences):
    rows, _ = normalize([dict(id="fixture", title=title, location=dict(display_name=display, area=area))], country)
    req = REQ.model_copy(update=dict(location=region, **preferences))
    return assess(rows[0], req, PLAN, CFG)


@pytest.mark.parametrize("display,area,region", [
    ("Dallas, TX", None, "Texas"), ("Austin", ["US", "Texas", "Travis County", "Austin"], "TX"),
    ("Houston, Harris County", ["United States", "TX", "Harris County"], "Texas, US"),
    ("Austin, Texas", None, "Texas, United States"), ("Plano TX 75024", None, "Texas"),
    ("Dallas, TX, USA", None, "TX, USA"), ("Round Rock, Texas", None, "Texas US"),
    (None, ["US", "Texas", "Travis County"], "Texas"),
])
def test_state_containment_and_optional_denominator(display, area, region):
    result = evaluate(display, area=area, region=region)
    assert result.classification == "relevant"
    assert result.score == 100 and result.scores == {"title": 100, "location": 100}
    assert not result.unknown and not result.review_required


@pytest.mark.parametrize("location,area,country", [
    ("San Diego, CA", None, "US"), ("Dallas, Texas", None, "CA"),
    ("Dallas, TX", ["Canada", "Ontario"], "US"),
    ("Dallas, TX", ["US", "California"], "US"),
    ("Texas County, Oklahoma", None, "US"), ("Austin, Minnesota", None, "US"),
    ("Houston", ["US", "California"], "US"),
])
def test_nonmatching_state_or_country(location, area, country):
    result = evaluate(location, area=area, country=country)
    assert result.classification == "irrelevant" and result.hard_exclusion


def test_missing_and_ambiguous_location():
    missing = evaluate(None)
    assert missing.classification == "insufficient_information"
    assert missing.scores["location"] is None and missing.review_required
    assert evaluate("Dallas").classification == "borderline"
    assert evaluate("Dallas, TX", region="Austin, Texas").classification != "relevant"
    assert evaluate("Austin, Texas", region="Austin, TX").classification == "relevant"
    rows, _ = normalize([dict(title=ROLE, location=dict(display_name="Dallas, TX", country_code="CA"))], "US")
    assert assess(rows[0], REQ, PLAN, CFG).hard_exclusion == "Wrong country"


@pytest.mark.parametrize("title", ["Senior Software Engineer", "Software Developer",
                                  "Software Development Engineer", "Software Programmer",
                                  "Staff Software Engineer", "Backend Software Engineer"])
def test_matching_roles(title):
    result = evaluate("Austin, TX", title)
    assert result.classification == "relevant" and "seniority" not in result.scores


def test_restrictions():
    assert evaluate("Dallas, TX", "Mechanical Engineer").classification == "irrelevant"
    assert evaluate("Dallas, TX", "Mechanical Engineer - Software Tools").classification == "irrelevant"
    assert evaluate("Dallas, TX", "Civil Engineer").classification == "irrelevant"
    assert evaluate("Dallas, TX", "Engineer").classification == "borderline"
    assert evaluate("Dallas, TX", "Senior Software Engineer", seniority="junior").hard_exclusion
    assert evaluate("Dallas, TX", work_mode="remote").classification == "borderline"
    assert evaluate("Dallas, TX", required_skills=["Python"]).classification != "relevant"


def test_software_proposal_and_scope_guards():
    valid = ["Software Developer", "Software Development Engineer", "Engineer, Software"]
    proposal = SoftwareProposal(primary_title=ROLE, alternative_titles=valid, strategy="Search exact role first.")
    plan = validate_plan({**PLAN.model_dump(), **proposal.model_dump()}, REQ, CFG)
    assert plan.alternative_titles == valid
    for title in ("Civil Engineer", "Senior Software Engineer", "Data Engineer", "Java Developer"):
        with pytest.raises(ValidationError):
            SoftwareProposal(primary_title=ROLE, alternative_titles=[title], strategy="Invalid")
        with pytest.raises(ValueError):
            validate_plan({**PLAN.model_dump(), "alternative_titles": [title]}, REQ, CFG)
    for change in (dict(location="Austin"), dict(country_code="CA"), dict(preferred_currency="CAD"),
                   dict(required_skills=["Java"]), dict(alternative_titles=[valid[0], valid[0]])):
        with pytest.raises(ValueError):
            validate_plan({**PLAN.model_dump(), **change}, REQ, CFG)
