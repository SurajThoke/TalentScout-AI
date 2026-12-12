"""Invariants independent of presentation templates and the Phase 10 choices function."""
from app.analytics.confidence_policy import weaker
from app.analytics.demand import title_key
from app.analytics.skill_normalization import normalize
from app.services.report_context import public
from app.verification.policy import excerpt_match


def recommendations(audit, state, data, cfg):
    rec = data["recommendations"]
    role = state["hiring_request"].job_role
    confidence = state["confidence_assessments"]
    title = next((t for t in state["demand_analysis"].titles if t.canonical == title_key(role)), None)
    items = rec["items"]
    audit.compare("recommendations.title_support",
                  [rec["recommended_title"], items[0]["status"], items[0]["supporting_count"]],
                  public([title.display_name, "available", title.count] if title else [role, "unvalidated", 0], cfg),
                  "requested title and exact observations")
    pay = state["compensation_analysis"]
    supported = (pay.usable_normalized >= cfg.salary_iqr_min_sample and pay.middle_50
                 and not confidence["compensation.salary"].validation_warnings)
    band = rec["salary_band"]
    audit.compare("recommendations.quartiles",
                  [band["minimum"], band["maximum"], band["currency"], band["period"],
                   items[1]["supporting_count"]] if band else None,
                  [pay.percentile_25, pay.percentile_75, pay.currency, "annual", pay.usable_normalized]
                  if supported else None, "disclosed annual interquartile range")
    analysis = state["skill_analysis"]
    frequencies = {f.canonical_name: f for f in analysis.frequencies} if analysis else {}
    names = rec["priority_skills"]
    requested = {normalize(x) for x in state["hiring_request"].required_skills}
    eligible = requested if requested else {n for n, row in frequencies.items() if row.supporting_count >= 2}
    support, levels = set(), [confidence["skills.dataset_coverage"].level]
    for name in names:
        if name in frequencies:
            row = frequencies[name]
            support.update(row.supporting_posting_ids)
            levels.append(confidence["skills.mentioned."+name].level)
    audit.compare("recommendations.skill_support",
                  [len(names), items[2]["supporting_count"], items[2]["confidence"]],
                  [len(set(names).intersection(frequencies, eligible)), len(support), weaker(*levels) if names else "Low"],
                  "distinct supported priorities and weakest applicable confidence")
    if frequencies:
        audit.compare("narrative.suitability", names, None, "role fit and skill interpretation",
                      status="not_automatically_verifiable")


def excerpts(audit, state, data):
    submitted = state["skill_plan"].get("rows", {})
    originals = {job.posting_id: job.description or "" for job in state["relevant_postings"]}
    for i, skill in enumerate((data["skills"] or {}).get("frequencies", [])):
        for j, (pid, quotes) in enumerate(skill["excerpts"].items()):
            for k, quote in enumerate(quotes):
                matches = [excerpt_match(quote, text) for text in (
                    submitted.get(pid, {}).get("description", ""), originals.get(pid, ""))]
                audit.compare(f"excerpt.{i}.{j}.{k}", matches, "exact or normalized",
                              "submitted and original text match", ids=[pid],
                              status="failed" if "missing" in matches else "passed")


def execution(audit, state, data, canonical, cfg):
    generation = data["generation"]
    info = state["report"]
    calls = [v.model_dump(mode="json") for k, v in state["provider_usage"].items() if k.startswith("report.")]
    audit.compare("research.report_usage", [generation["calls"], generation["usage"], generation["method"]],
                  [len(calls), public(calls, cfg), "LLM-assisted" if info["draft"] else "Deterministic fallback"],
                  "provider ledger and actual synthesis route")
    audit.compare("research.normalized_salaries", state["normalized_salaries"] == canonical["normalized_salaries"],
                  True, "posting-level salary normalization")
