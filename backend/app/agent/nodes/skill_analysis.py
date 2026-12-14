"""Checkpoint each bounded wave before deciding on recovery or final aggregation."""
from functools import partial
from time import time

from langgraph.types import Send

from app.analytics import batch_planner, skills
from app.schemas import AgentExecutionEvent, DataQualityReport
from app.services.skill_extraction import extract, Limiter, Worker


def log(state, entries, kind, message, **kwargs):
    seq = len(state["execution_events"]) + len(entries) + 1
    entries.append(AgentExecutionEvent(event_id=f'{state["run_id"]}:skills:{seq}',
        run_id=state["run_id"], thread_id=state["thread_id"], sequence_number=seq,
        node_name="skill_analysis", event_type=kind, message=message, **kwargs))


def prepare(state, cfg):
    entries = []
    start = time()
    log(state, entries, "skill_analysis_started", "Preparing canonical descriptions.")
    plan = batch_planner.plan(state["dataset"].postings, cfg)
    capacity = min(cfg.skill_input_tokens, cfg.skill_tpm or cfg.skill_input_tokens)
    queue, blocked = {}, []
    for key, ids in plan["initial"].items():
        rows = [plan["rows"][pid] for pid in ids]
        if batch_planner.estimate(rows) > capacity or cfg.skill_output_tokens < 728:
            blocked.extend(ids)
        else:
            queue[key] = ids
    plan.update(top_n=cfg.skill_top_n, start=start, queue=queue, blocked=blocked, active={}, stopped=False)
    log(state, entries, "batch_planning_completed",
        f'{len(plan["initial"])} batches, {len(plan["rows"])} eligible, '
        f'{len(plan["truncated"])} shortened, {len(blocked)} over token budget.')
    return dict(skill_plan=plan, execution_events=entries)


def schedule(state, cfg):
    plan = state["skill_plan"].copy()
    queue = plan["queue"].copy()
    results = {r.batch_id: r for r in state["batch_results"]}
    remaining = cfg.skill_calls - sum(r.usage.api_requests for r in results.values())
    entries = []
    usage = state["provider_usage"].copy()
    active = [results[key] for key in plan["active"]]
    if any(r.issue in ("authentication", "configuration")
           or (cfg.llm_provider == "groq" and r.issue == "rate_limit") for r in active):
        plan["stopped"] = True
    for result in sorted(active, key=lambda r: r.started_at):
        key, bad, stats = result.batch_id, result.failed_ids, result.usage
        usage["skills." + key] = stats
        log(state, entries, "batch_extraction_started", f"{key} {len(result.posting_ids)} postings.",
            timestamp=result.started_at)
        if result.issue in ("validation", "response"):
            log(state, entries, "batch_validation_failed", f"{key} {result.issue}, {len(bad)} unresolved.")
        log(state, entries, "batch_extraction_completed",
            f"{key} {len(result.successful_ids)} validated, {len(bad)} failed, "
            f"{stats.api_requests} calls, tokens {stats.total_tokens}, {remaining} calls left. "
            f"{result.issue or 'ok'}. Finished {len(results)} attempts across "
            f'{len(plan["initial"])} planned batches.', duration_seconds=stats.duration_seconds)
        if not bad:
            continue
        if not plan["stopped"] and cfg.skill_attempts > 1 and "." not in key and remaining:
            if result.issue == "response" and len(bad) > 1 and remaining < 2:
                log(state, entries, "batch_permanently_failed", f"{key} insufficient split budget.")
            elif result.issue == "response" and len(bad) > 1:
                mid = len(bad)//2
                queue[key+".1"], queue[key+".2"] = bad[:mid], bad[mid:]
                log(state, entries, "batch_split", f"{key} split into {mid} and {len(bad)-mid}.")
            else:
                queue[key+".1"] = bad
        else:
            log(state, entries, "batch_permanently_failed", f"{key} {len(bad)} unresolved.")
    wave = {}
    if not plan["stopped"]:
        for key in sorted(queue)[:min(remaining, cfg.skill_workers)]:
            wave[key] = queue.pop(key)
            if "." in key:
                log(state, entries, "batch_retry_started", f"{key} {len(wave[key])} postings.")
            log(state, entries, "batch_dispatched", f"{key} {len(wave[key])} postings.")
    if not wave:
        if queue and not plan["stopped"] and not remaining:
            log(state, entries, "budget_exhausted", f"{len(queue)} pending skill batches.")
        for key in queue:
            if "." in key:
                log(state, entries, "batch_permanently_failed", f"{key} recovery blocked.")
    plan.update(queue=queue, active=wave, remaining=remaining)
    return dict(skill_plan=plan, execution_events=entries, provider_usage=usage)


def dispatch(state):
    plan = state["skill_plan"]
    return [Send("extract_skills", Worker(batch_id=key, rows=[plan["rows"][i] for i in ids]))
            for key, ids in plan["active"].items()] or "aggregate_skills"


def finish(state):
    plan = state["skill_plan"]
    analysis = skills.aggregate(plan, state["batch_results"])
    entries = []
    if plan["blocked"]:
        analysis.limitations.append(f'{len(plan["blocked"])} postings exceeded configured token capacity.')
    if plan["queue"]:
        analysis.limitations.append("Provider stopped." if plan["stopped"] else "Skill call budget exhausted.")
    log(state, entries, "skill_normalization_completed", f"{len(analysis.frequencies)} unique skills.")
    log(state, entries, "skill_aggregation_completed",
        f"{analysis.successfully_analysed} successful, {analysis.failed_extractions} failed, "
        f"{len(analysis.unprocessed_ids)} unprocessed.")
    records = skills.evidence(state["dataset"].postings, analysis)
    log(state, entries, "skill_evidence_generated", f"{len(records)} skill metrics.")
    previous = [r for r in state["evidence_records"] if not r.metric_id.startswith("skills.")]
    quality = state["data_quality"].model_dump()
    quality.update(skill_successful=analysis.successfully_analysed, skill_eligible=analysis.total_eligible,
                   skill_extraction_coverage=analysis.extraction_coverage)
    analysis.duration_seconds = max(0, time()-plan["start"])
    log(state, entries, "skill_analysis_completed", f'{plan["remaining"]} calls left.',
        duration_seconds=analysis.duration_seconds)
    return dict(skill_analysis=analysis, evidence_records=previous+records,
                data_quality=DataQualityReport(**quality), warnings=analysis.limitations, execution_events=entries)


def attach(graph, previous, cfg):
    graph.add_node("prepare_skills", partial(prepare, cfg=cfg))
    graph.add_node("schedule_skills", partial(schedule, cfg=cfg))
    graph.add_node("extract_skills", partial(extract, cfg=cfg, limiter=Limiter(cfg)), input_schema=Worker)
    graph.add_node("aggregate_skills", finish)
    graph.add_edge(previous, "prepare_skills")
    graph.add_edge("prepare_skills", "schedule_skills")
    graph.add_conditional_edges("schedule_skills", dispatch, ["extract_skills", "aggregate_skills"])
    graph.add_edge("extract_skills", "schedule_skills")
