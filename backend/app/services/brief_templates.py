"""One assembly path for model-assisted and deterministic reports."""
import re

from app.analytics.confidence_policy import weaker
from app.schemas.market_brief import BriefDraft, MarketBrief, SalaryBand, Summary
from app.services.report_context import COVERAGE, PAY, VOLUME, assumptions, choices, public
from pydantic import TypeAdapter


SOURCE_NOTE = "Technical assessment prototype · Vacancy and salary data from The Adzuna API (https://www.adzuna.co.uk/)"


def number(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def market(location, code):
    names = {"IN": "India", "US": "United States", "GB": "United Kingdom", "CA": "Canada",
             "AU": "Australia", "DE": "Germany", "FR": "France", "NZ": "New Zealand",
             "AT": "Austria", "BE": "Belgium", "BR": "Brazil", "CH": "Switzerland",
             "IT": "Italy", "MX": "Mexico", "NL": "Netherlands", "PL": "Poland",
             "SG": "Singapore", "ZA": "South Africa"}
    suffix = location.split(",")[-1].strip().casefold()
    if suffix in {code.casefold(), names.get(code, code).casefold()}:
        return location
    return f"{location}, {code}"


def executive(state, draft):
    req, d, c, a = (state[k] for k in ("hiring_request", "demand_analysis", "compensation_analysis", "skill_analysis"))
    scope = re.sub(r"[.!?]+(?=\s|$)", "", f"{req.job_role} in {market(req.location, req.country_code)}")
    volume = f"the sample contains {d.total_relevant_unique:,} unique relevant postings"
    finding = "Evidence is insufficient for a salary or skill benchmark"
    if c and c.median is not None:
        finding = f"The disclosed annual median is {c.currency} {number(c.median)} across {c.usable_normalized} usable postings"
    elif a and a.frequencies:
        top = a.frequencies[0]
        name = re.sub(r"[.!?]+(?=\s|$)", "", top.canonical_name)
        finding = f"{name} appears in {top.supporting_count} of {a.successfully_analysed} analysed postings"
    caveat = draft.summary_caveat if draft else "Hiring difficulty remains unknown without comparable candidate data."
    result = f"For {scope}, {volume}. {finding}. {caveat}"
    return TypeAdapter(Summary).validate_python(result)


def project(state, cfg):
    info = state["report"]
    draft = BriefDraft.model_validate(info["draft"]) if info.get("draft") else None
    opt = choices(state, cfg)
    d, c, a = (state[k + "_analysis"] for k in ("demand", "compensation", "skill"))
    ledger = {r.evidence_id: r for r in state["evidence_records"]}
    by_metric = {r.metric_id: r.evidence_id for r in ledger.values()}
    confidence = state["confidence_assessments"]

    def finding(key, title, text, *, section=None, refs=None, extra=()):
        assessment = confidence[key]
        refs = assessment.evidence_ids if refs is None else refs
        if section and draft:
            text += " " + getattr(draft, section).text
        limits = [*assessment.limitations, *assessment.downgrade_reasons, *extra]
        return dict(insight_id="insight." + key, title=title, text=text, metric_ids=[key],
                    evidence_ids=refs, confidence=assessment.level, limitations=list(dict.fromkeys(limits)),
                    supporting_count=len({p for i in refs for p in ledger[i].supporting_posting_ids}))

    def ranked(rows):
        return ", ".join(f"{x.display_name} ({x.count})" for x in rows[:5]) or "Unavailable"

    dated = [i for i in confidence["demand.freshness"].evidence_ids
             if ledger[i].metric_id not in ("demand.freshness.unknown", "demand.missing_date_count")]
    demand = [
        finding(VOLUME, "Observed demand", f"{d.total_relevant_unique:,} unique relevant postings in the sample. "
                "This count does not measure the whole market.", section="demand"),
        finding("demand.unique_employers", "Employer reach",
                f"{d.unique_employers} identifiable employers. {d.missing_employer_count} postings lack a known employer."),
        finding("demand.freshness", "Posting freshness",
                f"Within 7, 14 and 30 days respectively: {d.last_7_days}, {d.last_14_days}, {d.last_30_days}. "
                f"{d.missing_date_count} dates unavailable. These windows overlap." if d.total_relevant_unique > d.missing_date_count
                else "No valid dates. Posting freshness cannot be assessed.", refs=dated),
        finding("demand.employer_rankings", "Leading advertisers", ranked(d.employers)),
        finding("demand.titles", "Observed job titles", ranked(d.titles))]
    pay = [finding(PAY, "Employer disclosures",
                   f"Annual midpoint median {c.currency} {number(c.median)} from {c.usable_normalized} usable disclosures. "
                   f"Middle 50%: {number(c.percentile_25)} to {number(c.percentile_75)}." if c and c.median is not None
                   else "No usable disclosed salary distribution is available.", section="compensation",
                   extra=c.limitations if c else [])]
    if c and "salary.disclosure_percentage" in by_metric:
        pay.append(finding(PAY, "Disclosure coverage", f"{c.employer_disclosed} of {c.total_eligible} postings "
                           "provide employer disclosures.", refs=[by_metric["salary.disclosure_percentage"]]))
        pay[-1]["metric_ids"] = ["salary.disclosure_percentage"]
        pay[-1]["insight_id"] = "insight.salary.disclosure_percentage"
    if c and c.estimates and c.estimates.sample_count:
        pay.append(finding("compensation.estimate", "Provider estimates", c.estimates.limitation))
    skills = [finding(COVERAGE, "Extraction coverage",
                      (f"{a.successfully_analysed} of {a.total_relevant} relevant postings analysed. " if a else
                       "Extraction unavailable. ") + "Missing analyses cannot establish absence.", section="skills")]
    names = opt["priority_skills"]
    for x in (a.frequencies if a else []):
        skills.append(finding("skills.mentioned." + x.canonical_name, x.canonical_name,
                              f"{x.supporting_count} of {x.eligible_analysed} successfully analysed postings. "
                              "Preferred mentions are optional."))
    band = None
    if opt["salary_reference"]:
        band = SalaryBand(minimum=c.percentile_25, maximum=c.percentile_75, currency=c.currency, period=c.period,
                          evidence_ids=[by_metric[PAY + suffix] for suffix in (".percentile_25", ".percentile_75")])

    def recommend(category, value, row, reason):
        identifier = "recommendation." + category
        return {**row, "insight_id": identifier, "recommendation_id": identifier, "category": category,
                "value": value, "text": row["text"] + (" " + reason if reason else ""),
                "status": "unavailable" if not value else "available" if row["supporting_count"] else "unvalidated"}

    title_refs = [by_metric[opt["title_metric"]]] if opt["title_metric"] else []
    title = finding("demand.titles", "Job title",
                    "Use the requested wording to align with observed advertisements." if title_refs else
                    "Retain the requested title as an unvalidated default. No matching title evidence.",
                    refs=title_refs)
    if not title_refs:
        title["confidence"] = "Low"
        title["limitations"].append("The requested title has no validated exact match.")
    else:
        title["metric_ids"] = [opt["title_metric"]]
        title["limitations"] = [
            f"Confidence reflects the title distribution across {confidence['demand.titles'].supporting_sample_size} "
            f"postings. {title['supporting_count']} matched the recommended title.",
            *[f"Title distribution: {note}" for note in title["limitations"]]]
    salary = finding(PAY, "Salary benchmark",
                     "Use the disclosed middle 50% as an indicative starting point. Check seniority and benefits."
                     if band else f"Withhold a benchmark until at least {cfg.salary_iqr_min_sample} usable "
                     "disclosures and validated quartiles are available.", refs=band.evidence_ids if band else
                     confidence[PAY].evidence_ids, extra=c.limitations if c else [])
    keys = ["skills.mentioned." + n for n in names]
    priority = finding(COVERAGE, "Priority skills",
                       ("Discuss these observed skills with the hiring manager. Keep preferences optional. "
                        "Overly restrictive requirements may narrow the candidate pool." if names else
                        "Validate requirements with the hiring manager. No supported priorities are available."),
                       refs=[i for k in keys for i in confidence[k].evidence_ids])
    if keys:
        priority["metric_ids"] = keys
        priority["limitations"] = [
            "Confidence uses the weakest rating across extraction coverage and individual skills. "
            "A posting mentioning several priorities counts once.",
            *[f"Extraction coverage: {note}" for note in priority["limitations"]]]
        for key in keys:
            priority["confidence"] = weaker(priority["confidence"], confidence[key].level)
            assessment = confidence[key]
            priority["limitations"].append(" ".join([assessment.justification, *assessment.downgrade_reasons]))
    else:
        priority["confidence"] = "Low"
        priority["limitations"].insert(0, "No skills met the evidence criteria for a recommendation.")
    items = [recommend("job_title", opt["title"], title, draft and draft.title_reason),
             recommend("salary_benchmark", band, salary, draft and draft.salary_reason),
             recommend("priority_skills", names or None, priority, draft and draft.skills_reason)]
    limits = [i.description for i in state["confidence_limitations"]]
    if state["hiring_outlook"].provisional:
        limits.append("The provisional Competitive label does not establish that this market is competitive.")
    if draft:
        limits.extend(draft.additional_limitations)
    notes = dict(original_request=state["original_input"], clarification_history=state["clarification_history"],
                 search_plan=state["search_plan"], approval=state["plan_approval"], retries=state["search_retry_count"],
                 search_attempts=state["search_attempts"], quality=state["data_quality"],
                 reference_time=state["analysis_reference"], stop_reason=state["stop_reason"],
                 relevant_postings_analysed=d.total_relevant_unique, assumptions=assumptions(state),
                 warnings=state["warnings"] + state["errors"], limitations=limits)
    if not state["original_input"].startswith("SYNTHETIC ONLY"):
        notes["assumptions"].append(SOURCE_NOTE)
    result = MarketBrief(report_id=state["run_id"], request=state["hiring_request"], summary=executive(state, draft),
        demand=d, compensation=c, skills=a, confidence=confidence, limitations=state["confidence_limitations"],
        insights=dict(demand=demand, compensation=pay, skills=skills), hiring_outlook=state["hiring_outlook"],
        recommendations=dict(items=items, recommended_title=opt["title"], salary_band=band, priority_skills=names,
                             justification=" ".join(x["text"] for x in items),
                             evidence_ids=sorted({i for x in items for i in x["evidence_ids"]})),
        run_notes=notes, evidence=list(ledger.values()), generation={k: info[k] for k in
            ("method", "fallback_reason", "context_bytes", "calls", "corrections", "errors", "usage")})
    return MarketBrief.model_validate(public(result.model_dump(mode="json"), cfg))
