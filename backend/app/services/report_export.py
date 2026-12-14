"""UTF-8 artifacts from a single public MarketBrief."""
from html import escape
from pathlib import Path
import re
from urllib.parse import quote

from app.schemas.common import vacancy_url
from app.schemas.market_brief import MarketBrief, SalaryBand
from app.services.brief_templates import SOURCE_NOTE, market, number
from app.verification.policy import VERSION, fingerprint


def fmt(value, suffix=""):
    if value is None:
        return "N/A"
    if isinstance(value, list):
        return ", ".join(map(fmt, value)) or "N/A"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return number(value) + suffix
    if isinstance(value, SalaryBand):
        return f"{value.currency} {fmt(value.minimum)} – {fmt(value.maximum)} / {value.period}"
    text = escape(" ".join(str(value).split()))
    return re.sub(r"([\\|\x60*_{}\[\]~#!])", r"\\\1", text)


def authorize(b):
    result = b.verification if b else None
    if (not result or not result.publication_eligible or result.policy_version != VERSION
            or result.status != "verified" or result.critical_count or result.failed
            or result.invalid_claim_ids or any(c.status == "failed" for c in result.checks)
            or any(i.blocks_publication for i in result.issues)
            or b.generation.verification != "verified" or fingerprint(b) != result.digest):
        raise ValueError("Final export requires an eligible, unchanged audited brief")
    return result


def markdown(b: MarketBrief):
    audit = authorize(b)
    req, n, g = b.request, b.run_notes, b.generation
    scope = [market(req.location, req.country_code), req.seniority, req.work_mode, req.industry]
    lines = [f"# Talent market brief — {fmt(req.job_role)}", "",
             " · ".join(fmt(x) for x in scope if x), "",
             f"Research reference {fmt(n.reference_time.isoformat())} · {g.method} · Structured checks passed"]
    lines.extend([f"Policy {audit.policy_version} · {audit.inspected} inspected · {audit.passed} passed · "
                  f"{audit.failed} failed · {audit.unverified} unverified · {audit.not_applicable} unavailable · "
                  f"{audit.critical_count} critical · {audit.warning_count} warnings · "
                  f"{audit.correction_attempt_count} corrections · publication approved · "
                  f"{audit.duration_seconds:.6f}s",
                  *("- " + fmt(x) for x in audit.limitations),
                  *(f"- {change.strategy} cleared {len(change.corrected_ids)} claims" for change in audit.history),
                  *("- " + fmt(i.claim_id) + " — " + fmt(i.description) for i in audit.issues)])
    if n.original_request.startswith("SYNTHETIC ONLY"):
        lines.insert(0, "**SYNTHETIC ONLY · Offline demonstration**\n")
    elif SOURCE_NOTE in n.assumptions:
        lines[2:2] = ["Technical assessment prototype · Vacancy and salary data from "
                      "[The Adzuna API](https://www.adzuna.co.uk/)", ""]
    refs = {r.evidence_id: i for i, r in enumerate(b.evidence, 1)}
    cited = set()

    def cite(ids):
        cited.update(ids)
        ranges = []
        for index in sorted(refs[i] for i in ids):
            if ranges and ranges[-1][1] + 1 == index:
                ranges[-1][1] = index
            else:
                ranges.append([index, index])
        return ", ".join(f"E{x}–E{y}" if x != y else f"E{x}" for x, y in ranges) or "N/A"

    def section(title):
        lines.extend(["", "## " + title, ""])

    def table(headers, rows):
        lines.extend(["", "| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)])
        for row in rows or [[None] * len(headers)]:
            lines.append("| " + " | ".join(map(fmt, row)) + " |")

    def findings(rows):
        for row in rows:
            value = " · " + fmt(row.value) + " (" + row.status + ")" if hasattr(row, "value") else ""
            if lines[-1]:
                lines.append("")
            lines.extend([f"**{fmt(row.title)}{value}** — {fmt(row.text)}", "",
                          f"Supporting postings {row.supporting_count} · {row.confidence} confidence · {cite(row.evidence_ids)}"])
            if row.limitations:
                lines.append("  \n" + fmt(" ".join(row.limitations)))

    section("Executive summary")
    lines.append(fmt(b.summary))
    section("Hiring demand")
    findings(b.insights.demand)
    table(["Top employer", "Postings", "Sample %"], [(x.display_name, x.count, x.percentage)
                                                    for x in b.demand.employers[:5]])
    section("Compensation intelligence")
    c = b.compensation
    findings(b.insights.compensation)
    rows = []
    if c:
        lines.append(f"Disclosure rate {fmt(c.disclosure_percentage, '%')}. {fmt(c.methodology)}")
        for label, row, count in [("Employer disclosed", c, c.usable_normalized),
                                  ("Provider estimate", c.estimates, getattr(c.estimates, "sample_count", None))]:
            if row:
                rows.append((label, count, row.currency, row.period, row.percentile_25, row.median, row.percentile_75))
    table(["Source", "Usable", "Currency", "Period", "P25", "Median", "P75"], rows)
    section("Skill intelligence")
    a = b.skills
    findings(b.insights.skills[:1])
    if a:
        lines.append(f"Coverage among eligible descriptions {fmt(a.extraction_coverage, '%')}, "
                     f"across relevant postings {fmt(a.dataset_coverage, '%')}.")
        lines.extend(fmt(note) for note in a.limitations)
    index = {x.title: x for x in b.insights.skills[1:]}
    table(["Skill", "Postings", "Analysed %", "All relevant %", "Required", "Preferred", "Confidence", "Evidence"],
          [(x.canonical_name, x.supporting_count, x.percentage, x.dataset_percentage,
            x.classification_counts.get("required"), x.classification_counts.get("preferred"),
            index[x.canonical_name].confidence, cite(index[x.canonical_name].evidence_ids))
           for x in (a.frequencies if a else []) if x.canonical_name in index])
    section("Hiring recommendations")
    findings(b.recommendations.items)
    section("Hiring outlook")
    o = b.hiring_outlook
    lines.append(f"**{o.level}** · {o.confidence} confidence · {cite(o.evidence_ids)}")
    if o.provisional:
        lines.append("Provisional fallback only. The evidence does not establish that this market is competitive.")
    lines.extend([fmt(o.reason), "Missing indicators — " + fmt(o.missing_indicators), fmt(o.limitations)])
    section("Evidence and confidence")
    table(["Measure", "Confidence", "Support", "Eligible", "Evidence"],
          [(k, v.level, v.supporting_sample_size, v.eligible_sample_size, cite(v.evidence_ids))
           for k, v in b.confidence.items()])
    sources = {}
    for r in b.evidence:
        if r.evidence_id in cited:
            lines.append(f"- E{refs[r.evidence_id]} · {fmt(r.metric_id)} · {r.supporting_count} postings · {r.evidence_id}")
            for ref in r.references:
                if ref.source_url:
                    sources[ref.posting_id] = quote(vacancy_url(ref.source_url), safe=":/?&=%.-_")
    if sources:
        lines.extend(["", "### Public sources", ""])
        lines.extend(f"- [{fmt(k)}]({url})" for k, url in sources.items())
    section("Research run notes")
    q = n.quality
    lines.append("- Original request — " + fmt(n.original_request))
    lines.append(f"- Validated role {fmt(req.job_role)} · Location {fmt(market(req.location, req.country_code))} · "
                 f"Requested skills {fmt(req.required_skills)} · Constraints {fmt(req.additional_constraints)}")
    for exchange in n.clarification_history:
        answers = {x.question_id: x.answer for x in exchange.answers}
        for question in exchange.questions:
            lines.append(f"- {fmt(question.question)} — {fmt(answers.get(question.question_id))}")
    approval = "Edited" if n.approval and n.approval.edited_plan else "Approved" if n.approval else "No review recorded"
    plan = n.search_plan
    lines.extend([f"- {approval} · {fmt(plan.primary_title)} in {fmt(plan.location)} · {plan.max_age_days} days · "
                  f"{fmt(plan.strategy)}", f"- Alternatives {fmt(plan.alternative_titles)} · Target {plan.target_postings} · "
                  f"Minimum {plan.min_relevant_postings}", f"- Adaptive retries {n.retries} · Stop reason {fmt(n.stop_reason)}",
                  f"- Raw {q.raw_received} · Duplicates {q.duplicates} · Relevant {n.relevant_postings_analysed}",
                  f"- Borderline {q.borderline} · Irrelevant {q.irrelevant} · Insufficient information {q.insufficient_information}",
                  f"- {g.method} · {g.calls} synthesis calls · {g.corrections} corrections · "
                  f"Fallback reason {fmt(g.fallback_reason)}"])
    for attempt in n.search_attempts:
        lines.append(f"- Attempt {attempt.attempt_number} · {fmt([p.keyword for p in attempt.parameters])} · "
                     f"{attempt.status} · {attempt.returned_postings} returned · {fmt(attempt.outcome)}")
    section("Assumptions and limitations")
    lines.extend("- " + fmt(x) for x in dict.fromkeys(n.assumptions + n.limitations + n.warnings + g.errors)
                 if x != SOURCE_NOTE)
    return "\n".join(lines) + "\n"


def render(brief):
    authorize(brief)
    return {"json": brief.model_dump_json(indent=2), "md": markdown(brief)}


def save(brief, directory):
    authorize(brief)
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    stem = "brief-" + re.sub(r"[^a-zA-Z0-9_-]", "_", brief.report_id)[:64]
    for extension, data in render(brief).items():
        path = root / f"{stem}.{extension}"
        path.write_text(data, encoding="utf-8", newline="\n")
        yield path.resolve()
