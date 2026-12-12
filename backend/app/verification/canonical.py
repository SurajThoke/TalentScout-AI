"""Recompute from retained records without reading the generated report."""
from types import SimpleNamespace

from app.analytics import (batch_planner, compensation, demand, evidence_builder,
                           hiring_outlook, salary_normalization, skills, uncertainty)
from app.analytics.confidence import Evaluation
from app.schemas import BatchAnalysisResult
from app.services import quality
from app.services.deduplication import resolve
from app.services.skill_extraction import validate_posting


def validated_batches(work, results):
    batches = {}
    for batch in results:
        BatchAnalysisResult.model_validate(batch.model_dump())
        if batch.batch_id in batches and batch != batches[batch.batch_id]:
            raise ValueError("Conflicting batch replay")
        if not set(batch.posting_ids) <= work["rows"].keys():
            raise ValueError("Batch outside submitted sample")
        for pid, extraction in batch.extraction_results.items():
            raw = dict(posting_id=pid, status="ok", skills=[m.model_dump() for m in extraction.mentions])
            checked = validate_posting(raw, work["rows"][pid]["description"])
            if checked.mentions != extraction.mentions:
                raise ValueError("Unvalidated mention or instruction in source")
        batches[batch.batch_id] = batch
    return [batches[k] for k in sorted(batches)]


def rebuild(state, cfg):
    dataset = state["dataset"]
    jobs = dataset.postings if dataset else []
    attempts = dataset.attempts if dataset else []
    canonical, duplicates = resolve(state["observations"], cfg.near_duplicate_threshold)
    retained = {a.posting_id for a in state["assessments"] if a.classification == "relevant"}
    if (canonical != state["canonical"] or duplicates != state["duplicates"]
            or jobs != state["relevant_postings"]
            or jobs != [o.posting for o in canonical if o.posting.posting_id in retained]):
        raise ValueError("Canonical sample mismatch")
    calls = [call for a in attempts for call in a.calls]
    if calls != state["search_attempts"] or attempts != state["attempts"]:
        raise ValueError("Inconsistent search history")
    windows = [p.max_age_days for call in calls for p in call.parameters if p.max_age_days]
    plan = state["search_plan"]
    d = demand.analyze(jobs, plan, state["analysis_reference"], windows)
    rows = salary_normalization.normalize_all(jobs, plan.preferred_currency, cfg)
    pay = compensation.analyze(rows, plan.preferred_currency, cfg)
    records = evidence_builder.build(jobs, d, rows, pay)
    q = quality.report(state)
    analysis = None
    work = state["skill_plan"]
    if work:
        source = batch_planner.plan(jobs, cfg)
        if any(source[k] != work[k] for k in ("rows", "ineligible", "truncated")):
            raise ValueError("Untraceable extraction inputs")
        batches = validated_batches(work, state["batch_results"])
        analysis = skills.aggregate(work, batches)
        if work["blocked"]:
            analysis.limitations.append(f'{len(work["blocked"])} postings exceeded configured token capacity.')
        if work["queue"]:
            analysis.limitations.append("Provider stopped." if work["stopped"] else "Skill call budget exhausted.")
        analysis.duration_seconds = state["skill_analysis"].duration_seconds
        records.extend(skills.evidence(jobs, analysis))
        q.skill_successful = analysis.successfully_analysed
        q.skill_eligible = analysis.total_eligible
        q.skill_extraction_coverage = analysis.extraction_coverage
    elif state["batch_results"]:
        raise ValueError("Missing submitted text")
    result = dict(state, batch_results=batches if work else [], demand_analysis=d,
                  normalized_salaries=rows, compensation_analysis=pay,
                  evidence_records=records, skill_analysis=analysis, data_quality=q,
                  search_retry_count=max(0, len(attempts)-1))
    if dataset is None:
        # Legacy empty runs have no retrieval snapshot and no search caps to apply.
        result["dataset"] = SimpleNamespace(postings=[], attempts=[], quality=q,
                                            sufficiency=SimpleNamespace(minimum_met=True))
    evaluation = Evaluation(result, cfg.confidence_policy)
    evaluation.evaluate_demand()
    evaluation.evaluate_compensation(cfg)
    evaluation.evaluate_skills()
    result.update(confidence_assessments=evaluation.results,
                  confidence_policy_version=cfg.confidence_policy.version)
    result["confidence_limitations"] = uncertainty.build(result, cfg.confidence_policy)
    result["hiring_outlook"] = hiring_outlook.determine(result)
    return result
