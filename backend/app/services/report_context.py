"""Public projections only. Never serialize AgentState into a model prompt."""
import json
import re

from app.analytics.demand import title_key
from app.analytics.skill_normalization import normalize

VOLUME = "demand.total_relevant_unique"
PAY = "compensation.salary"
COVERAGE = "skills.dataset_coverage"
SECTIONS = {"demand": VOLUME, "compensation": PAY, "skills": COVERAGE}


def public(data, cfg):
    secrets = [v.get_secret_value() for v in (cfg.google_api_key, cfg.groq_api_key,
                                              cfg.adzuna_app_key, cfg.adzuna_app_id)
               if v and len(v.get_secret_value()) >= 5]

    def clean(value):
        if isinstance(value, dict):
            return {clean(k): clean(v) for k, v in value.items()}
        if isinstance(value, (tuple, list)):
            return [clean(x) for x in value]
        if not isinstance(value, str):
            return value
        for secret in secrets:
            value = value.replace(secret, "[redacted]")
        value = re.sub(r"\b(?:AIza[\w-]{30,}|(?:sk-|gsk_)[\w-]{16,})", "[redacted]", value)
        value = re.sub(r"(?i)https?://[^\s/]*@[^\s]+|https?://\S+\?[^\s]*(?:token|key|auth|signature|password|app_id)=[^\s]+",
                       "[private link]", value)
        return re.sub(r"(?i)\b(?:bearer\s+|(?:[\w-]*(?:api[_-]?key|password|token|app_key|secret))\s*[:=]\s*)\S+",
                      "[redacted]", value)
    return clean(data)


def encode(context):
    return json.dumps(context, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def choices(state, cfg):
    d, c, a = (state[k + "_analysis"] for k in ("demand", "compensation", "skill"))
    req = state["hiring_request"]
    confidence = state["confidence_assessments"]
    # Only an exact observed match can change the requested title's presentation.
    title = next((t for t in d.titles if t.canonical == title_key(req.job_role)
                  and confidence["demand.titles"].evidence_ids), None)
    salary = bool(c and c.usable_normalized >= cfg.salary_iqr_min_sample and c.middle_50
                  and confidence[PAY].evidence_ids and not confidence[PAY].validation_warnings)
    requested = {normalize(x) for x in req.required_skills}
    ranked = sorted((x for x in a.frequencies
                     if confidence["skills.mentioned." + x.canonical_name].evidence_ids
                     and (x.canonical_name in requested if requested else x.supporting_count >= 2)),
                    key=lambda x: (-x.classification_counts.get("required", 0), -x.supporting_count)) if a else []
    return dict(title=title.display_name if title else req.job_role,
                title_metric=f"demand.title.{title.canonical}.count" if title else None,
                salary_reference=PAY if salary else None, minimum_disclosures=cfg.salary_iqr_min_sample,
                priority_skills=[x.canonical_name for x in ranked[:3]])


def assumptions(state):
    return list(dict.fromkeys([*state["assumptions"], *(
        note for row in state["normalized_salaries"] for note in row.conversion_assumptions)]))


def build(state, cfg):
    d, a, c = state["demand_analysis"], state["skill_analysis"], state["compensation_analysis"]
    options = choices(state, cfg)
    if cfg.llm_provider == "groq":
        # The draft can cite only these sections. Keep the complete ledger for the audit.
        records = {r.evidence_id: r for r in state["evidence_records"]}
        metrics = {}
        for key in SECTIONS.values():
            item = state["confidence_assessments"][key]
            metrics[key] = dict(level=item.level, available=item.available,
                                support=item.supporting_sample_size, eligible=item.eligible_sample_size,
                                evidence={i: [records[i].metric_id, records[i].computed_value, records[i].unit]
                                          for i in item.evidence_ids[:2]})
        req = state["hiring_request"]
        return public(dict(sections=SECTIONS, choices=options, metrics=metrics,
                           request=dict(role=req.job_role, location=req.location, country=req.country_code),
                           demand=dict(postings=d.total_relevant_unique, employers=d.unique_employers),
                           compensation=dict(usable=c.usable_normalized, disclosed=c.employer_disclosed,
                                             currency=c.currency, middle_50=c.middle_50) if c else None,
                           coverage=a.dataset_coverage if a else None,
                           skills={x.canonical_name: x.classification_counts for x in (a.frequencies if a else [])
                                   if x.canonical_name in options["priority_skills"]}), cfg)
    skills = {x.canonical_name: dict(count=x.supporting_count, analysed_pct=x.percentage,
              dataset_pct=x.dataset_percentage, classification=x.classification_counts)
              for x in (a.frequencies if a else []) if x in a.frequencies[:10]
              or x.canonical_name in options["priority_skills"]}
    keys = [VOLUME, "demand.unique_employers", "demand.freshness", "demand.employer_rankings",
            "demand.titles", PAY, "compensation.estimate", COVERAGE,
            *("skills.mentioned." + name for name in skills)]
    records = {r.evidence_id: r for r in state["evidence_records"]}
    metrics = {}
    for key in keys:
        item = state["confidence_assessments"][key]
        refs = item.evidence_ids
        if key in ("demand.titles", "demand.employer_rankings"):
            kind, groups = ("title", d.titles) if key == "demand.titles" else ("employer", d.employers)
            top = {f"demand.{kind}.{g.canonical}.count" for g in groups[:5]}
            refs = [i for i in refs if records[i].metric_id in top]
        metrics[key] = dict(level=item.level, available=item.available,
                            limitations=item.limitations + item.downgrade_reasons,
                            evidence={i: [records[i].metric_id, records[i].computed_value, records[i].unit]
                                      for i in refs})
    return public(dict(request=state["hiring_request"].model_dump(mode="json", exclude={"original_request"}),
                       scope=state["search_plan"].model_dump(mode="json"), metrics=metrics,
                       employers={x.display_name: x.count for x in d.employers[:5]},
                       titles={x.display_name: x.count for x in d.titles[:5]}, skills=skills,
                       compensation=c.model_dump(mode="json", include={"disclosure_percentage", "employer_disclosed",
                           "total_eligible", "usable_normalized", "currency", "period", "methodology", "limitations",
                           "median", "middle_50", "exclusion_counts"}) if c else None,
                       quality=state["data_quality"].model_dump(mode="json", exclude={"warnings"}),
                       outlook=state["hiring_outlook"].model_dump(mode="json", exclude={"evidence_ids"}),
                       assumptions=assumptions(state), limitations=[i.description for i in state["confidence_limitations"]],
                       choices=options, sections=SECTIONS), cfg)
