"""Checkpoint one cumulative evidence snapshot after each bounded retrieval batch."""

from collections import Counter
from time import perf_counter

from app.agent.nodes.intake import events
from app.agent.nodes.retrieval import budget, pages
from app.schemas.common import RunStatus
from app.schemas.preparation import Attempt, EvidenceDataset, EvidenceSufficiencyResult, ResourceUsage
from app.services.deduplication import resolve
from app.services.quality import report
from app.services.relevance import assess


def deduplicate(state, cfg):
    start = perf_counter()
    canonical, duplicates = resolve(state["observations"], cfg.near_duplicate_threshold)
    near = sum(d.method == "near" for d in duplicates)
    log = events(state, "deduplicate",
                 ("deduplication_started", f"Attempt {state['search_retry_count']}, cumulative observations."),
                 ("exact_duplicates_identified", f"Exact duplicates {len(duplicates)-near}."),
                 ("near_duplicates_identified", f"Near duplicates {near}."),
                 ("deduplication_completed", f"Unique postings {len(canonical)}."), started=start)
    return dict(canonical=canonical, duplicates=duplicates, execution_events=log)


def evaluate_relevance(state, cfg):
    start = perf_counter()
    rows = [o.posting for o in state["canonical"]]
    assessments = [assess(p, state["hiring_request"], state["search_plan"], cfg) for p in rows]
    retained = [p for p, a in zip(rows, assessments) if a.classification == "relevant"]
    counts = Counter(a.classification for a in assessments)
    log = events(state, "evaluate_relevance",
                 ("relevance_started", f"Reviewing {len(rows)} postings."),
                 ("relevance_completed", f"Relevant {len(retained)}, borderline {counts['borderline']}, "
                  f"irrelevant {counts['irrelevant']}, insufficient information {counts['insufficient_information']}, "
                  f"duplicates {len(state['duplicates'])}."),
                 started=start)
    return dict(assessments=assessments, relevant_postings=retained, execution_events=log)


def assess_quality(state, cfg):
    start = perf_counter()
    q = report(state)
    acceptance = f"{q.acceptance_rate}%" if q.acceptance_rate is not None else "unavailable"
    log = events(state, "assess_quality", ("quality_completed",
                 f"Received {q.raw_received}, rejected {q.rejected_raw}, acceptance {acceptance}."),
                 *(("warning", w) for w in q.warnings), started=start)
    return dict(data_quality=q, execution_events=log)


def history(state):
    previous = state["attempts"]
    number = state["search_retry_count"]
    calls = state["search_attempts"][sum(len(a.calls) for a in previous):]
    # An improved canonical copy of an existing vacancy is not a discovery.
    old = {o.posting.posting_id for o in state["observations"] if o.attempt < number}
    old.update(d.canonical_id for d in state["duplicates"] if d.duplicate_id in old)
    fresh = {o.posting.posting_id for o in state["canonical"]} - old
    accepted = fresh.intersection(p.posting_id for p in state["relevant_postings"])
    return Attempt(
        number=number, previous=previous[-1].strategy if previous else {}, strategy=state["strategy"],
        reason=state["adjustment"], calls=calls, raw=sum(c.returned_postings for c in calls),
        new_unique=len(fresh), new_relevant=len(accepted),
        duplicates=sum(o.attempt == number for o in state["observations"]) - len(fresh),
        rejected=len(fresh)-len(accepted), http=sum(c.api_requests for c in calls),
        rounds=state["selection_rounds"]-sum(a.rounds for a in previous),
        seconds=perf_counter()-state["attempt_started"], outcome=state["stop_reason"])


def assess_sufficiency(state, cfg):
    start = perf_counter()
    plan, q = state["search_plan"], state["data_quality"]
    attempt = history(state)
    remaining = budget(state, cfg)
    remaining["postings"] = cfg.max_postings_per_run - len(state["raw_postings"])
    retries = cfg.max_search_retries - attempt.number
    met = q.relevant_postings >= plan.min_relevant_postings
    reasons, entries = [], []
    if attempt.number:
        entries.append(("adaptive_retrieval_completed",
                        f"Retry {attempt.number} added {attempt.new_relevant} relevant in {attempt.seconds:.3f}s."))
    entries.append(("threshold_evaluated",
                    f"Relevant {q.relevant_postings}/{plan.min_relevant_postings}. Remaining {remaining}."))
    if not met:
        reasons.append(f"Need {plan.min_relevant_postings-q.relevant_postings} more relevant unique postings.")
        entries.append(("insufficient_evidence", reasons[0]))
        if not retries:
            reasons.append("Adaptive retry budget exhausted.")
            entries.append(("retry_budget_exhausted", reasons[-1]))
        if not all(remaining.values()):
            reasons.append("Run resource budget exhausted.")
            entries.append(("resource_budget_exhausted", reasons[-1]))
        if not attempt.calls or attempt.calls[-1].status == "failed":
            reasons.append(attempt.outcome)
    result = EvidenceSufficiencyResult(
        relevant=q.relevant_postings, minimum=plan.min_relevant_postings, target=plan.target_postings,
        minimum_met=met, target_met=q.relevant_postings >= plan.target_postings,
        remaining_retries=retries, remaining=remaining, warnings=q.warnings, reasons=reasons)
    return dict(sufficiency=result, attempts=[*state["attempts"], attempt],
                execution_events=events(state, "assess_sufficiency", *entries, started=start))


def route_evidence(state):
    result = state["sufficiency"]
    calls = state["attempts"][-1].calls
    if (result.minimum_met or not result.remaining_retries or not all(result.remaining.values())
            or not calls or calls[-1].status == "failed" or state["status"] != RunStatus.RETRIEVAL_COMPLETE):
        return "finalize_evidence"
    return "adapt"


def adapt(state, cfg):
    start = perf_counter()
    available = pages(state)
    if not available:
        message = "No unused approved titles or pages remain."
        result = state["sufficiency"]
        return dict(strategy={}, stop_reason=message,
                    sufficiency=result.model_copy(update={"reasons": [*result.reasons, message]}),
                    execution_events=events(state, "adapt", ("warning", message), started=start))
    q = state["data_quality"]
    unused = {k: v for k, v in available.items() if v == 1}
    rejected = Counter(a.hard_exclusion or a.classification for a in state["assessments"]
                       if a.classification != "relevant")
    diversify = unused and (q.duplicates or rejected or not q.unique_postings)
    strategy = unused if diversify else available
    action = "Try unused approved titles" if diversify else "Continue unused approved pages"
    reason = (f"{action} within {state['search_plan'].max_age_days} days. "
              f"{q.duplicates} duplicates, {q.borderline} borderline, {q.irrelevant} irrelevant, "
              f"{q.insufficient_information} with insufficient information.")
    number = state["search_retry_count"] + 1
    return dict(strategy=strategy, adjustment=reason, search_retry_count=number,
                attempt_started=start, stop_reason=None, status=RunStatus.RUNNING,
                execution_events=events(state, "adapt", ("strategy_adapted", reason),
                                        ("adaptive_retry_started", f"Retry {number}."), started=start))


def finalize_evidence(state, cfg):
    start = perf_counter()
    rows = state["relevant_postings"]
    ids = {p.posting_id for p in rows}
    result = state["sufficiency"]
    warnings = list(dict.fromkeys(state["warnings"] + result.warnings + result.reasons))
    reason = state["stop_reason"]
    if reason in ("Retrieval batch evaluated.", "Collection target reached.", "Approved pages exhausted."):
        exhausted = [key for key, value in result.remaining.items() if not value]
        if not result.minimum_met and (not result.remaining_retries or exhausted):
            limits = ([] if result.remaining_retries else ["adaptive retries"]) + exhausted
            reason = (f"Budget exhausted ({', '.join(limits)}). "
                      f"Retained {result.relevant} of {result.minimum} required relevant postings.")
        elif reason == "Retrieval batch evaluated." and result.minimum_met:
            reason = "Minimum relevant sample reached."
    resources = ResourceUsage(
        tool_calls=len(state["search_attempts"]), http_requests=sum(a.http for a in state["attempts"]),
        selection_rounds=state["selection_rounds"],
        gemini_calls=sum(row.provider == "gemini" for row in state["provider_usage"].values()),
        groq_calls=sum(row.provider == "groq" for row in state["provider_usage"].values()),
        attempt_seconds=sum(a.seconds for a in state["attempts"]))
    dataset = EvidenceDataset(resources=resources,
        status="evidence_ready" if rows else "no_evidence", postings=rows,
        source_calls={o.posting.posting_id: o.call for o in state["canonical"] if o.posting.posting_id in ids},
        assessments=state["assessments"], duplicates=state["duplicates"], attempts=state["attempts"],
        quality=state["data_quality"], sufficiency=result, assumptions=state["assumptions"],
        warnings=warnings, provider_usage=state["provider_usage"])
    return dict(dataset=dataset, stop_reason=reason, warnings=warnings, execution_events=events(
        state, "finalize_evidence", ("evidence_finalized",
            f"{dataset.status} with {len(rows)} postings. {reason} Resources {resources.model_dump()}."),
        started=start))
