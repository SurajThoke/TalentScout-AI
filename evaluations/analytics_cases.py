from datetime import timedelta

import test_analytics as a
import test_preparation as prep
from test_confidence_scenarios import scenario
from test_confidence import evaluate, fixture
from app.analytics import batch_planner, skills
from app.analytics.skill_normalization import normalize
from app.config import Settings
from app.services.skill_extraction import validate
from scripts.test_agent import synthetic_response, synthetic_run


def financial(case, perf):
    f = case.fixture
    if f == "firms":
        posts = [
            a.post(
                i,
                company_name=name,
                published_at=a.NOW - timedelta(days=i * 7) if i < 3 else None,
                title="Python Developer" if i == 4 else a.PLAN.primary_title,
            )
            for i, name in enumerate(["Zeta", "Alpha", "Alpha", "Zeta", None])
        ]
        demand, _, _, ledger = a.analyze(posts)
        return dict(
            **demand.model_dump(),
            ranking=[x.canonical for x in demand.employers],
            primary=demand.titles[0].count,
            ledger=all(
                e.supporting_count == len(set(e.supporting_posting_ids))
                and set(e.supporting_posting_ids) <= set("01234")
                for e in ledger
            ),
        )
    if f == "units":
        return {
            p: a.analyze([a.post(salary=a.salary(period=p))])[1][0].midpoint
            for p in ["annual", "monthly", "hourly"]
        }
    if f == "sources":
        pay = [a.salary(500000, 700000, source=source)
               for source, count in [("employer-disclosed", 25), ("provider-estimated", 30), ("unknown", 5)]
               for _ in range(count)] + [None] * 40
    elif f == "mixed":
        pay = [a.salary(i - 1, i + 1) for i in [10, 20, 30, 40]] + [
            a.salary(999, 999, source="provider-estimated"),
            a.salary(source="unknown"),
            a.salary(currency="USD"),
            None,
        ]
    elif f == "invalid":
        pay = [a.salary(20, 10), a.salary(0, 1), a.salary(None, 10), a.salary(-1, 10)]
    elif f == "extreme":
        pay = [a.salary(i, i) for i in range(1, 100)] + [a.salary(10000, 100000)]
    else:
        pay = [a.salary(i - 50000, i + 50000) for i in range(500000, 1300001, 200000)]
    _, rows, c, _ = a.analyze([a.post(i, salary=s) for i, s in enumerate(pay, 1)])
    return dict(
        **c.model_dump(),
        estimated=c.estimates.median if c.estimates else None,
        flagged=c.diagnostics.get("Outside IQR fences"),
        excluded=sum(r.midpoint is None for r in rows),
    )


def relevance(case, perf):
    def ad(key, **changes):
        return prep.posting(key, **{"work_mode": "remote", "seniority": "senior", **changes})

    rows = [
        ad("A", provider_job_id="42"),
        ad("copy", provider_job_id="42", description=None),
        ad("B", company_name="Other", description=prep.DESCRIPTION + " worldwide"),
        ad("near", company_name="Other"),
        ad("TX", country_code="US", location="Austin, Texas"),
        ad("junior", seniority="intern"),
        ad("office", work_mode="onsite"),
        ad("sales", title="Sales Manager"),
    ]
    unique, dup = prep.resolve(
        [prep.Observation(posting=p, attempt=0, call=i + 1) for i, p in enumerate(rows)], 0.9
    )
    ids = sorted(
        r.posting.posting_id
        for r in unique
        if prep.review(r.posting, work_mode="remote", seniority="senior").classification == "relevant"
    )
    return dict(ids=ids, **{k: sum(d.method == k for d in dup) for k in ("identity", "near")})


def confidence(case, perf):
    if case.fixture == "partial-search":
        state = fixture([a.post(i) for i in range(60)], "partial")
        item = evaluate(state).assessments["demand.total_relevant_unique"]
        return dict(
            base=item.base_level,
            level=item.level,
            explained=any("partial" in r for r in item.downgrade_reasons),
        )
    if case.fixture == "partial-skills":
        state, summary = scenario(100, analysed=60, eligible=100)
        parent = summary.assessments["skills.dataset_coverage"]
        item = summary.assessments["skills.mentioned.Python"]
        return dict(
            coverage=parent.coverage_percentage,
            skills=parent.level,
            base=item.base_level,
            level=item.level,
            missing=len(state["skill_analysis"].unprocessed_ids),
        )
    _, total, paid = case.fixture.split("-")
    analysed = 95 if paid == "60" else 0
    _, result = scenario(int(total), int(paid), analysed=analysed, eligible=analysed)
    metrics, o = result.assessments, result.outlook
    salary = metrics["compensation.salary"]
    return dict(
        level=salary.level,
        support=salary.supporting_sample_size,
        outlook=o.level,
        confidence=o.confidence,
        provisional=o.provisional,
        limitations=bool(o.limitations and o.missing_indicators and "supply" in o.reason),
        demand=metrics["demand.total_relevant_unique"].level,
        skills=metrics["skills.dataset_coverage"].level,
    )


def measure(state, perf):
    if state["warnings"]:
        perf["warnings"] = [f"{len(state['warnings'])} graph warnings. Content withheld."]
    usage = list(state["provider_usage"].values())
    attempts = state["search_attempts"]
    perf.update(
        model_calls=sum(x.api_requests or 0 for x in usage if x.provider != "adzuna"),
        tool_calls=len(attempts),
        http=sum(x.api_requests for x in attempts),
        retries=state["search_retry_count"],
        batches=len(state["batch_results"]),
        batch_seconds=[b.usage.duration_seconds for b in state["batch_results"] if b.usage],
        tokens=[x.total_tokens for x in usage if x.total_tokens is not None] or None,
    )
    if b := state["final_brief"]:
        perf.update(method=b.generation.method, corrections=b.verification.correction_attempt_count)


def skill(case, perf):
    if case.fixture == "uneven":
        from app.schemas import BatchAnalysisResult

        posts, batches = [], []
        for label, size, hits in [("A", 20, 10), ("B", 5, 5)]:
            sources = {f"{label}{i}": "Python required." if i < hits else "Join our team."
                       for i in range(size)}
            posts.extend(a.post(key, description=text) for key, text in sources.items())
            mention = dict(name="Python", requirement="required", category="language", excerpt="Python required.")
            rows = [dict(posting_id=key, status="ok", skills=[mention] if "Python" in text else [])
                    for key, text in sources.items()]
            results, issue = validate(dict(batch_id=label, postings=rows), label, sources)
            if issue:
                raise ValueError("Invalid synthetic batch")
            batches.append(BatchAnalysisResult(batch_id=label, posting_ids=list(sources),
                successful_ids=list(results), failed_ids=[], extraction_results=results))
        plan = batch_planner.plan(posts, a.CFG)
        def python_frequency(groups):
            analysis = skills.aggregate(plan, groups)
            return next(row for row in analysis.frequencies if row.canonical_name == "Python")
        combined = python_frequency(batches)
        return dict(batch_a=python_frequency(batches[:1]).percentage,
                    batch_b=python_frequency(batches[1:]).percentage,
                    analysed=combined.eligible_analysed, supporting=combined.supporting_count,
                    frequency=combined.percentage, replay=python_frequency(batches + batches[:1]) == combined)
    if case.fixture == "aliases":
        plan = batch_planner.plan(
            [a.post(1, description="JS required. " * 400), a.post(2)],
            Settings(_env_file=None, skill_chars=100),
        )
        js = dict(name="JS", requirement="required", category="language", excerpt="JS required.")
        rows = [
            dict(posting_id="1", status="ok", skills=[js, js]),
            dict(posting_id="2", status="ok", skills=[]),
        ]
        data, _ = validate(
            dict(batch_id="b", postings=rows), "b", {"1": "JS required. JS required.", "2": "Join us."}
        )
        return dict(
            distinct=len({normalize(k) for k in ("C", "C++", "C#", "Java", "JavaScript")}),
            alias=normalize("JS") == normalize("JavaScript"),
            empty=not data["2"].mentions,
            truncated="1" in plan["truncated"],
            missing=plan["ineligible"],
            unique=len(data["1"].required),
        )

    def respond(prompt):
        if "batch-0002" in prompt[-1][1]:
            raise TimeoutError("synthetic")
        return synthetic_response(prompt)

    state = (
        synthetic_run(250, skill_workers=2)
        if case.fixture == "large"
        else synthetic_run(26, respond, skill_workers=1, skill_calls=2, skill_batch_size=13)
    )
    measure(state, perf)
    plan, batches, analysis = state["skill_plan"], state["batch_results"], state["skill_analysis"]
    assigned = sum(plan["initial"].values(), [])
    posts = {p.posting_id: p.description for p in state["dataset"].postings}
    freq = analysis.frequencies[0]
    return dict(
        assigned=len(assigned),
        partition=sorted(assigned) == sorted(posts),
        analysed=analysis.successfully_analysed,
        coverage=analysis.extraction_coverage,
        frequency=freq.percentage,
        required=freq.classification_counts["required"],
        preferred=analysis.preferred[0].supporting_count,
        replay=skills.aggregate(plan, batches[::-1] + batches).frequencies == analysis.frequencies,
        exact_ids=sorted(freq.supporting_posting_ids) == sorted(posts),
        excerpts=all(
            m.excerpt in posts[k]
            for b in batches
            for k, x in b.extraction_results.items()
            for m in x.mentions
        ),
        limited=any("Incomplete coverage" in s for s in analysis.limitations),
    )
