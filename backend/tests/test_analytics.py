"""Synthetic unit fixtures only. No market data or external requests."""

from datetime import datetime, timedelta, timezone

import pytest

from app.analytics import compensation, demand, evidence_builder, salary_normalization
from app.config import Settings
from app.schemas import JobPosting, SalaryRecord, SearchPlan
from app.services.normalization import normalize

NOW = datetime(2026, 1, 31, 12, tzinfo=timezone.utc)
CFG = Settings(_env_file=None)
PLAN = SearchPlan(primary_title="Python Engineer", alternative_titles=["Python Developer"],
                  location="Bangalore", country_code="IN", preferred_currency="INR",
                  target_postings=100, min_relevant_postings=50, max_age_days=90, strategy="Fixture")


def post(i=0, **kwargs):
    return JobPosting(**dict(dict(provider="synthetic", posting_id=str(i), retrieved_at=NOW,
                                   title=PLAN.primary_title), **kwargs))


def salary(low=10, high=20, **changes):
    return SalaryRecord(**dict(dict(minimum=low, maximum=high, period="annual", currency="INR",
                                    source="employer-disclosed"), **changes))


def analyze(posts):
    d = demand.analyze(posts, PLAN, NOW)
    rows = salary_normalization.normalize_all(posts, "INR", CFG)
    c = compensation.analyze(rows, "INR", CFG)
    return d, rows, c, evidence_builder.build(posts, d, rows, c)


def test_empty():
    d, rows, c, evidence = analyze([])
    assert d.unique_employers == d.total_relevant_unique == c.usable_normalized == 0
    assert not d.employers and not rows and not d.titles
    assert c.median is c.percentile_25 is c.middle_50 is c.period is None
    assert c.availability_percentage is c.disclosure_percentage is c.estimated_percentage is c.usable_percentage is None
    assert c.limitations and all(e.supporting_count == 0 for e in evidence)


def test_input_validation():
    with pytest.raises(ValueError):
        analyze([post(), post()])
    with pytest.raises(ValueError):
        demand.analyze([], PLAN, NOW.replace(tzinfo=None))
    d, rows, c, _ = analyze([post()])
    d.metric_support["last_7_days"].append("invented")
    with pytest.raises(ValueError):
        evidence_builder.build([post()], d, rows, c)


def test_ranking_and_aliases():
    posts = [post(1, company_name="Zeta, Ltd.", title="Python Developer"),
             post(2, company_name="ZETA Limited", title="Senior Python Engineer"),
             post(3, company_name="Alpha Pvt Ltd", title=" PYTHON  engineer "),
             post(4, company_name="alpha private limited"), post(5, company_name="Unknown"), post(6)]
    d = demand.analyze(posts, PLAN, NOW)
    assert d.unique_employers == 2 and d.known_employer_count == 4 and d.missing_employer_count == 2
    assert [e.canonical for e in d.employers] == ["alpha private limited", "zeta limited"]
    assert d.employers[0].percentage == pytest.approx(100/3)
    assert d.employers[1].supporting_posting_ids == ["1", "2"]
    assert {t.category: t.count for t in d.titles} == {"primary": 4, "alternative": 1, "other": 1}
    assert d.titles[0].aliases == ["Python Engineer", "PYTHON engineer"]
    assert demand.employer_key("Alpha staffing") != demand.employer_key("Alpha")
    assert d == demand.analyze(posts[::-1], PLAN, NOW)


def test_freshness_boundaries():
    zone = timezone(timedelta(hours=5, minutes=30))
    dates = [NOW-timedelta(days=day) for day in (0, 7, 14, 21, 30, 31, -1)]
    posts = [post(i, published_at=date.astimezone(zone)) for i, date in enumerate(dates)]
    posts += [post(8), post(9, published_at=NOW-timedelta(days=7, microseconds=1))]
    d = demand.analyze(posts, PLAN, NOW, [30, 90, 30])
    assert d.search_windows_days == [30, 90]
    assert list(d.freshness_buckets.values()) == [2, 2, 1, 1, 1, 2]
    assert (d.last_7_days, d.last_14_days, d.last_30_days) == (2, 4, 6)
    assert d.missing_date_count == 2 and d.older_than_30_days == 1
    assert sum(d.date_distribution.values()) == 7
    assert "future" in d.limitations[-1]


@pytest.mark.parametrize("period,factor", [
    ("annual", 1), ("monthly", 12), ("weekly", 52), ("daily", 260), ("hourly", 2080)])
def test_units(period, factor):
    p = post(salary=salary(period=period))
    row = salary_normalization.normalize(p, "INR", CFG)
    assert row.original == p.salary
    assert row.period == "annual" and row.currency == "INR"
    assert (row.minimum, row.midpoint, row.maximum) == (10*factor, 15*factor, 20*factor)
    assert bool(row.conversion_assumptions) == (factor != 1)


@pytest.mark.parametrize("value,reason", [
    (None, "Missing salary"), (salary(None, 10), "Incomplete range"),
    (salary(10, None), "Incomplete range"), (salary(0, 10), "Nonpositive salary"),
    (salary(20, 10), "Reversed range"), (salary(-2), "Malformed salary fields"),
    (salary(float("nan")), "Malformed salary fields"), (salary(high=float("inf")), "Malformed salary fields"),
    (salary("bad"), "Malformed salary fields"), (salary(currency=None), "Unknown currency"),
    (salary(currency="USD"), "Incompatible or unspecified target currency"),
    (salary(period=None), "Unknown pay period"),
])
def test_invalid_pay_preserves_demand(value, reason):
    d, rows, c, _ = analyze([post(salary=value)])
    assert d.total_relevant_unique == 1 and rows[0].exclusion_reason == reason
    assert c.usable_normalized == 0 and c.median is None
    assert c.exclusion_counts == {reason: 1}


@pytest.mark.parametrize("arrangement", ["part_time", "contract", "part-time", "freelance"])
def test_schedule(arrangement):
    row = post(employment_type=arrangement, salary=salary(period="monthly"))
    assert salary_normalization.normalize(row, "INR", CFG).exclusion_reason
    assert salary_normalization.normalize(post(employment_type=arrangement, salary=salary()), "INR", CFG).midpoint == 15


def test_provider_origin():
    posts, _ = normalize([dict(id=str(i), title="Role", salary_min=5, salary_max=10,
                               salary_is_predicted=value, contract_type="permanent", contract_time="part_time")
                          for i, value in enumerate(["1", "0", None])], "IN")
    assert posts[0].contract_time == "part_time"
    _, rows, c, _ = analyze(posts)
    assert sorted(r.origin for r in rows) == ["provider-estimated", "unknown", "unknown"]
    assert c.employer_disclosed == 0 and c.salary_available == 3 and c.median is None


def test_fixed_and_estimated():
    _, _, c, _ = analyze([post(salary=salary(22, 22))])
    assert c.minimum == c.maximum == c.median == 22 and c.middle_50 == (22, 22)
    _, _, c, _ = analyze([post(salary=salary(provider_estimate=True))])
    assert c.estimates.median == 15 and c.median is None and c.usable_normalized == 0


def test_global_quartiles_and_support():
    posts = [post(i, salary=salary(i*10-1, i*10+1), source_url=f"https://example.org/job?id={i}")
             for i in range(1, 5)]
    posts += [post(5, salary=salary(999, 999, source="provider-estimated")),
              post(6, salary=salary(source="unknown")), post(7, salary=salary(currency="USD")), post(8)]
    before = [p.model_dump_json() for p in posts]
    d, rows, c, ledger = analyze(posts)
    assert c.median == 25 and c.middle_50 == (17.5, 32.5)
    assert (c.minimum, c.maximum, c.usable_normalized) == (10, 40, 4)
    assert c.estimates.median == 999 and c.estimates.sample_count == 1
    assert c.availability_percentage == 87.5 and c.disclosure_percentage == 62.5
    assert c.usable_percentage == 50 and c.estimated_percentage == 12.5
    assert c.unknown_source == c.missing_salary == 1
    assert ledger == evidence_builder.build(posts[::-1], d, rows[::-1], c)
    assert len({e.evidence_id for e in ledger}) == len(ledger)
    assert all(e.supporting_count == len(e.supporting_posting_ids)
               and set(e.supporting_posting_ids) <= {p.posting_id for p in posts} for e in ledger)
    metrics = {e.metric_id: e for e in ledger}
    for field in ("median", "percentile_25", "percentile_75"):
        e = metrics["compensation.salary." + field]
        assert e.unit == "INR/annual"
        assert e.computed_value == getattr(c, field)
        assert e.supporting_posting_ids == ["1", "2", "3", "4"]
        assert len(e.references) == 4 and e.references[0].source_url.endswith("?id=1")
    assert metrics["salary.disclosure_percentage"].supporting_count == 5
    assert metrics["compensation.estimate.median"].supporting_posting_ids == ["5"]
    assert [p.model_dump_json() for p in posts] == before


@pytest.mark.parametrize("n", [100, 251, 300])
def test_large_sample(n):
    posts = [post(i, salary=salary(i, i)) for i in range(1, n)]
    posts.append(post(n, salary=salary(10000, 100000)))
    d, _, c, _ = analyze(posts)
    assert d.total_relevant_unique == c.usable_normalized == n
    assert c.median == (n+1)/2 and c.maximum == 55000
    assert sum(b.count for b in c.histogram) == n
    assert c.histogram[-1].upper == 55000 and c.histogram[-1].upper_inclusive
    assert c.histogram[-1].supporting_posting_ids == [str(n)]
    assert c.diagnostics == {"Wide advertised range": [str(n)], "Outside IQR fences": [str(n)]}

