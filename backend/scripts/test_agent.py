"""Interactive LLM and Adzuna retrieval demo."""

import argparse
import json

import sys
from pathlib import Path
from time import perf_counter

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.nodes.retrieval import budget
from app.config import Settings
from app.schemas.common import RunStatus
from app.services.agent import AgentService
from app.services.report_export import save


def display_number(value, suffix=""):
    return "N/A" if value is None else f"{value:,.2f}{suffix}"


def show_analytics(demand, pay, salaries, evidence):
    print("Relevant postings", demand.total_relevant_unique, "unique employers", demand.unique_employers)
    print("UTC reference", demand.reference_time.isoformat(), "search windows (days)", demand.search_windows_days)
    print("Last 7 / 14 / 30 days", demand.last_7_days, demand.last_14_days, demand.last_30_days)
    print("Exclusive age buckets (days)", demand.freshness_buckets)
    for label, groups in (("Top employers", demand.employers), ("Top titles", demand.titles)):
        print(label, "(% of all retained postings)")
        for group in groups[:5]:
            print(" ", json.dumps(group.display_name), group.count, display_number(group.percentage, "%"))
    for note in demand.limitations:
        print(note)
    if pay:
        print("Any salary", display_number(pay.availability_percentage, "%"),
              "disclosed", display_number(pay.disclosure_percentage, "%"),
              "estimated", pay.provider_estimated, display_number(pay.estimated_percentage, "%"))
        print("Usable disclosed", pay.usable_normalized, display_number(pay.usable_percentage, "%"),
              "units", pay.currency or "N/A", pay.period or "N/A")
        print("Median", display_number(pay.median), "middle 50% (P25 to P75)",
              display_number(pay.percentile_25), "to", display_number(pay.percentile_75))
        print("Primary exclusions", pay.exclusion_counts)
        print("Flags", {name: len(ids) for name, ids in pay.diagnostics.items()})
        est = pay.estimates
        print("Usable estimates only", est.sample_count, "median", display_number(est.median),
              est.currency or "N/A", est.period or "N/A")
        print(pay.methodology, *pay.limitations, est.limitation)
        for note in sorted({a for row in salaries for a in row.conversion_assumptions}):
            print(note)
    else:
        print("Compensation N/A")
    print("Metric evidence records", len(evidence))
    for item in evidence:
        if item.metric_id in {"demand.total_relevant_unique", "demand.unique_employers",
                              "salary.disclosure_percentage", "compensation.salary.median",
                              "compensation.estimate.median"}:
            print(item.metric_id, "support", item.supporting_count, "/", item.eligible_count,
                  "source links", len(item.references))


def analytics_demo():
    from datetime import datetime, timedelta, timezone

    from app.analytics import compensation, demand, evidence_builder, salary_normalization
    from app.schemas import JobPosting, SearchPlan

    print("SYNTHETIC OFFLINE ANALYTICS ONLY - no real market evidence")
    cfg = Settings(_env_file=None)
    now = datetime(2026, 1, 31, tzinfo=timezone.utc)
    plan = SearchPlan(primary_title="Data Analyst", alternative_titles=["Analyst Data"],
                      location="Bangalore", country_code="IN", preferred_currency="INR",
                      target_postings=300, min_relevant_postings=50, max_age_days=90, strategy="Fixture only")
    rows = []
    for i in range(300):
        salary = dict(minimum=40000+i*100, maximum=50000+i*100, period="monthly", currency="INR",
                      source="provider-estimated" if i % 5 == 1 else "employer-disclosed")
        rows.append(JobPosting(posting_id=f"demo-{i}", provider="synthetic", retrieved_at=now,
                               title="Data Analyst" if i % 3 else "Analyst Data",
                               published_at=now-timedelta(days=i % 45), location=plan.location,
                               company_name=f"Fixture {i % 12}", salary=salary if i % 5 else None))
    start = perf_counter()
    result = demand.analyze(rows, plan, now, [90])
    records = salary_normalization.normalize_all(rows, plan.preferred_currency, cfg)
    pay = compensation.analyze(records, plan.preferred_currency, cfg)
    evidence = evidence_builder.build(rows, result, records, pay)
    elapsed = perf_counter()-start
    show_analytics(result, pay, records, evidence)
    print(f"Local analytics including evidence for {len(rows)} synthetic postings took {elapsed:.6f}s")
    return 0


def show_evidence(state):
    data = state["dataset"]
    if not data:
        return
    for a in data.attempts:
        print("Initial" if not a.number else f"Adaptive retry {a.number}", a.reason)
        print("Raw", a.raw, "new unique", a.new_unique, "new relevant", a.new_relevant,
              "duplicates", a.duplicates, "excluded", a.rejected, "HTTP", a.http,
              "rounds", a.rounds, f"{a.seconds:.3f}s", a.outcome)
    print(data.status, data.sufficiency.model_dump_json(indent=2))
    print("Quality", data.quality.model_dump_json(indent=2))
    print("Resources", data.resources.model_dump_json(indent=2))
    from app.services.relevance import place
    postings = {o.posting.posting_id: o.posting for o in state["canonical"]}
    for a in data.assessments:
        p = postings[a.posting_id]
        print(json.dumps(dict(title=p.title, location=place(p.location), area=p.location_area,
                              country=p.country_code, scores=a.scores, final=a.score,
                              classification=a.classification, reason=a.explanation)))


    show_analytics(state["demand_analysis"], state["compensation_analysis"],
                   state["normalized_salaries"], state["evidence_records"])


def offline_demo():
    from unittest.mock import Mock, patch

    import httpx
    from langchain_core.messages import AIMessage

    print("SYNTHETIC OFFLINE DEMO ONLY - no real market evidence")
    cfg = Settings(_env_file=None, adzuna_app_id="demo", adzuna_app_key="demo",
                   require_plan_approval=False, results_per_page=2, initial_tool_calls=1,
                   min_relevant_postings=2, target_postings=4, max_age_days=30)
    role = "Python Developer"
    other = "Python Engineer"
    market = dict(location="Bangalore", country_code="IN")
    model = Mock()
    model.with_structured_output.return_value = model.bind_tools.return_value = model
    model.invoke.side_effect = [
        dict(parsed=dict(job_role=role, ambiguous=[], **market), raw=None),
        dict(parsed=dict(primary_title=role, alternative_titles=[other], strategy="Search approved titles."), raw=None),
        *(AIMessage(content="", tool_calls=[dict(name="search_jobs", id=f"demo{i}",
            args=dict(keyword=title, page=1, results_per_page=2, max_age_days=30, **market))])
          for i, title in enumerate([role, other]))]
    row = dict(id="fixture1", title=role, location={"display_name": "Bengaluru"})
    pages = iter([[row, dict(row, id="fixture2", title="Sales Manager")],
                  [row, dict(row, id="fixture3", title=other)]])

    def send(client, request, **kwargs):
        return httpx.Response(200, json={"results": next(pages), "count": 2}, request=request)

    start = perf_counter()
    with patch("app.providers.gemini.create_model", return_value=model), patch.object(httpx.Client, "send", send):
        state = AgentService(cfg).start("Python Developer in Bangalore")
    show_evidence(state)
    print(f"Active time {perf_counter()-start:.3f}s")
    return 0 if state["sufficiency"].minimum_met and state["search_retry_count"] == 1 else 1


def show_skills(state):
    a = state["skill_analysis"]
    if not a:
        return
    plan, results = state["skill_plan"], state["batch_results"]
    completed = sum(set(ids) <= set(a.successful_ids) for ids in plan["initial"].values())
    print(f"Skills | relevant {a.total_relevant}, eligible {a.total_eligible}, "
          f"planned {len(plan['initial'])}, fully analysed batches {completed}, attempts {len(results)}")
    print(f"Successful {a.successfully_analysed}, failed {a.failed_extractions}, "
          f"unprocessed {len(a.unprocessed_ids)}, coverage {display_number(a.extraction_coverage, '%')}, "
          f"unique skills {len(a.frequencies)}")
    print("Top ten | % of successful postings | required / preferred / unspecified | aliases")
    for row in a.frequencies[:10]:
        counts = row.classification_counts
        print(row.canonical_name, display_number(row.percentage, "%"),
              " / ".join(str(counts[k]) for k in ("required", "preferred", "unspecified")),
              ", ".join(row.aliases))
    tokens = [r.usage.total_tokens for r in results if r.usage.total_tokens is not None]
    print("Skill evidence", sum(r.metric_id.startswith("skills.") for r in state["evidence_records"]),
          "LLM invocations", sum(r.usage.api_requests for r in results),
          "reported tokens", sum(tokens) if tokens else "N/A", f"({len(tokens)} attempts reporting)",
          f"skill duration {a.duration_seconds:.3f}s")


def synthetic_response(prompt):
    data = json.loads(prompt[-1][1])
    for row in data["postings"]:
        alias = row["description"].split()[0]
        row["skills"] = [dict(name=alias, requirement="required", category="language",
                              excerpt=f"{alias} required.")]
        if "Docker" in row["description"]:
            row["skills"].append(dict(name="Docker", requirement="preferred", category="devops",
                                      excerpt="Docker a plus."))
        row["status"] = "ok"
        del row["description"], row["title"]
    return dict(parsed=data, raw=None)


def synthetic_run(n=250, respond=synthetic_response, **options):
    from unittest.mock import Mock, patch
    import httpx
    from langchain_core.messages import AIMessage

    demo_pay = options.pop("demo_pay", False)
    size = min(50, n)
    cfg = Settings(_env_file=None, adzuna_app_id="demo", adzuna_app_key="demo", skills_enabled=True,
                   require_plan_approval=False, results_per_page=size, target_postings=n,
                   min_relevant_postings=n, **options)
    role = "Python Developer"
    market = dict(location="Bangalore", country_code="IN")
    model, worker = Mock(), Mock()
    model.with_structured_output.return_value = model.bind_tools.return_value = model
    worker.with_structured_output.return_value = worker
    worker.invoke.side_effect = respond
    model.invoke.side_effect = [
        dict(parsed=dict(job_role=role, ambiguous=[], **market), raw=None),
        dict(parsed=dict(primary_title=role, alternative_titles=[], strategy="Search exact role."), raw=None),
        AIMessage(content="", tool_calls=[dict(name="search_jobs", id=f"demo{i}",
            args=dict(keyword=role, page=i+1, results_per_page=size, max_age_days=30, **market))
            for i in range((n+size-1)//size)])]
    pages = iter(range(0, n, size))

    def send(client, request, **kwargs):
        offset = next(pages)
        rows = [dict(id=str(i), title=role, location={"display_name": "Bengaluru"},
                     **(dict(salary_min=600000+i*10000, salary_max=800000+i*10000,
                             salary_is_predicted="0") if demo_pay else {}),
                     company={"display_name": f"Fixture {i}"},
                     description=("JS" if i % 2 else "JavaScript") + " required."
                     + (" Docker a plus." if i % 3 else ""))
                for i in range(offset, min(offset+size, n))]
        return httpx.Response(200, json={"results": rows, "count": n}, request=request)

    from app.services.normalization import normalize
    from app.schemas import SalaryRecord

    def fixture_normalize(rows, country):
        records, warnings = normalize(rows, country)
        if demo_pay:
            for job in records:
                job.salary = SalaryRecord(minimum=job.salary.minimum, maximum=job.salary.maximum,
                                          source="employer-disclosed", currency="INR", period="annual")
        return records, warnings

    with patch("app.providers.gemini.create_model", side_effect=lambda cfg, **kw: worker if kw else model), \
            patch("app.tools.jobs_search.normalize", fixture_normalize), \
            patch.object(httpx.Client, "send", send):
        return AgentService(cfg).start("SYNTHETIC ONLY — Python Developer in Bangalore")


def show_confidence(state):
    summary = state.get("confidence_summary")
    if not summary:
        return
    print(f"Evidence strength | policy {summary.policy_version} | 0 additional LLM calls")
    for key, item in summary.assessments.items():
        rate = item.coverage_percentage
        coverage = "N/A" if rate is None else f"{rate:.1f}%"
        print(f"{key} | {item.justification} Coverage {coverage}")
        for reason in item.downgrade_reasons:
            print("  ", reason)
    a = state["skill_analysis"]
    if a:
        print("Eligible extraction coverage", display_number(a.extraction_coverage, "%"),
              f"({a.successfully_analysed}/{a.total_eligible}), {len(a.ineligible_ids)} ineligible")
        for note in summary.assessments["skills.dataset_coverage"].limitations:
            print("  ", note)
    o = summary.outlook
    print(f"Outlook | {o.level} | {o.confidence} confidence | provisional fallback {o.provisional}")
    print(o.reason, o.observed_indicators)
    print("Missing supply indicators", ", ".join(o.missing_indicators))
    print("Major limitations")
    for issue in summary.major_limitations:
        print(" -", issue.description)


def show_verification(result):
    print(f"Verification {result.status} | policy {result.policy_version} | {result.duration_seconds:.6f}s")
    print(f"Inspected {result.inspected} | passed {result.passed} | failed {result.failed} | "
          f"not automatically verifiable {result.unverified} | unavailable {result.not_applicable}")
    print(f"Critical {result.critical_count} | warnings {result.warning_count} | "
          f"corrections {result.correction_attempt_count} | publication eligible {result.publication_eligible}")
    for change in result.history:
        print(change.strategy, "corrected", change.corrected_ids)
    for issue in result.issues:
        print(issue.severity, issue.claim_id, issue.description)


def verification_demo(adversarial):
    from unittest.mock import patch
    from app.services.report_generation import assemble

    print("SYNTHETIC ONLY | mocked providers | no live calls")
    corrupt = adversarial

    def generate(state, cfg):
        nonlocal corrupt
        brief = assemble(state, cfg)
        if corrupt:
            corrupt = False
            brief.demand.total_relevant_unique += 100
            brief.compensation.median *= 2
            brief.summary = "There is a talent shortage. Hiring will take two weeks."
            brief.recommendations.priority_skills.append("InventedSkill")
            brief.evidence[0].evidence_id = "invented"
        return brief

    with patch("socket.socket.connect", side_effect=AssertionError("Offline demo")), patch(
            "app.services.report_generation.assemble", side_effect=generate):
        state = synthetic_run(12, reports_enabled=True, report_llm=False, demo_pay=True)
    if adversarial:
        print("Corrupted candidate")
        show_verification(state["initial_verification"])
        print("After deterministic correction and reverification")
    show_verification(state["verification_result"])
    return int(not state["publication_eligible"] or (adversarial and not state["initial_verification"].failed))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verification-demo", action="store_true", help="Offline synthetic audit")
    parser.add_argument("--adversarial-demo", action="store_true", help="Offline corrupted synthetic audit")
    parser.add_argument("--report-demo", action="store_true", help="Offline synthetic brief and exports")
    parser.add_argument("--deterministic", action="store_true", help="Disable LLM report synthesis")
    parser.add_argument("--export-dir", type=Path, help="Save JSON and Markdown")
    parser.add_argument("--confidence-demo", action="store_true", help="Offline synthetic confidence run")
    parser.add_argument("--skills", action="store_true", help="Enable LLM skill extraction")
    parser.add_argument("--skills-demo", action="store_true", help="250 synthetic postings, mocked providers")
    parser.add_argument("--skills-smoke", action="store_true", help="Live search and one extraction call at most")
    parser.add_argument("--smoke", action="store_true", help="One live search of up to five jobs")
    parser.add_argument("--offline-demo", action="store_true", help="Synthetic adaptive run without network")
    parser.add_argument("--analytics-demo", action="store_true", help="Local synthetic 300-posting benchmark")
    parser.add_argument("request", nargs="*")
    options = parser.parse_args()
    if options.verification_demo or options.adversarial_demo:
        return verification_demo(options.adversarial_demo)
    if options.report_demo:
        print("SYNTHETIC ONLY | mocked providers | no live calls")
        state = synthetic_run(12, reports_enabled=True, report_llm=False, demo_pay=True)
        show_verification(state["verification_result"])
        if not state["publication_eligible"]:
            return 1
        print(state["report_exports"]["md"])
        for path in save(state["final_brief"], (options.export_dir or Path("reports")) / "synthetic"):
            print(path)
        return 0
    if options.confidence_demo:
        print("SYNTHETIC ONLY | mocked providers | no live calls")
        state = synthetic_run(60)
        show_confidence(state)
        return int(bool(state["confidence_warnings"]))
    if options.analytics_demo:
        return analytics_demo()
    if options.offline_demo:
        return offline_demo()
    cfg = Settings()
    cfg.reports_enabled = True
    if options.deterministic or options.smoke or options.skills_smoke:
        cfg.report_llm = False
    if options.skills_demo:
        print("SYNTHETIC ONLY | mocked LLM and Adzuna | no live calls")
        start = perf_counter()
        state = synthetic_run()
        show_skills(state)
        print(f"Full graph {perf_counter()-start:.3f}s")
        return 0 if state["skill_analysis"].successfully_analysed == 250 else 1
    if options.skills or options.skills_smoke:
        cfg.skills_enabled = True
    if options.skills_smoke:
        cfg.skill_calls = min(1, cfg.skill_calls)
    if options.smoke or options.skills_smoke:
        cfg = cfg.model_copy(update=dict(target_postings=min(5, cfg.target_postings),
                                         min_relevant_postings=1, max_postings_per_run=min(5, cfg.max_postings_per_run),
                                         results_per_page=min(5, cfg.results_per_page),
                                         max_tool_calls=1, max_http_requests=1,
                                         max_selection_rounds=min(2, cfg.max_selection_rounds)))
    service = AgentService(cfg)
    request = " ".join(options.request) or input("Hiring request > ")
    print("Assessing request with LLM...")
    started = perf_counter()
    state = service.start(request)
    elapsed = perf_counter() - started
    thread = state["thread_id"]
    print(f"Run     {state['run_id']}\nThread  {thread}")
    while pause := service.pending(thread):
        if pause["interrupt_type"] == "plan_approval":
            print(json.dumps(pause["payload"], indent=2), pause["limits"])
            action = input("[a]pprove, [e]dit and approve, [c]ancel > ").strip().lower()
            if action not in ("a", "e", "c"):
                continue
            decision = {"approved": action != "c"}
            if action == "e":
                plan = pause["payload"].copy()
                for field in pause["editable_fields"]:
                    value = input(f"{field} [{plan[field]}] > ").strip()
                    if value:
                        plan[field] = int(value) if value.isdecimal() and len(value) <= 4 else 0
                decision["edited_plan"] = plan
            started = perf_counter()
            try:
                state = service.resume(thread, decision)
            except ValueError:
                print("Invalid edit. Check positive counts, minimum <= target and limits.")
            elapsed += perf_counter() - started
            continue
        print(f"\nRound {pause['clarification_round']}  {pause['payload']['explanation']}")
        answers = []
        for q in pause["payload"]["questions"]:
            print(q["question"])
            if q["suggested_answers"]:
                print("Suggestions  " + " / ".join(q["suggested_answers"]))
            answer = input("> ").strip()
            while q["required"] and not answer:
                answer = input("Please enter an answer > ").strip()
            if answer:
                answers.append(dict(question_id=q["question_id"], answer=answer))
        started = perf_counter()
        state = service.resume(thread, answers)
        elapsed += perf_counter() - started

    print(f"\nStatus  {state['status']}")
    if state["hiring_request"]:
        print(state["hiring_request"].model_dump_json(indent=2))
    print("Clarification history")
    for item in state["clarification_history"]:
        print(item.model_dump_json(indent=2))
    print("Assumptions  " + (" ".join(state["assumptions"]) or "None"))
    for message in state["warnings"] + state["errors"]:
        print(message)
    if state["search_plan"]:
        print(state["search_plan"].model_dump_json(indent=2))
    for event in state["execution_events"]:
        if event.event_type in ("tool_selected", "tool_rejected"):
            print(event.message)
    for attempt in state["search_attempts"]:
        print("search_jobs", attempt.parameters[0].model_dump_json(), attempt.outcome,
              "returned", attempt.returned_postings, "normalized", attempt.normalized_postings,
              "added", attempt.newly_retained, "query total", attempt.provider_result_count,
              f"{attempt.duration_seconds:.2f}s")
    rows = state["raw_postings"]
    print("Collected", len(rows), "with URL", sum(bool(p.source_url) for p in rows),
          "with salary amounts", sum(bool(p.salary and (p.salary.minimum is not None or
                                                        p.salary.maximum is not None)) for p in rows))
    for row in rows[:3]:
        print(json.dumps([str(v)[:100] if v else None for v in
                          (row.title, row.company_name, row.location, row.source_url)]))
    print("Remaining", budget(state, cfg), "Adzuna HTTP requests",
          sum(a.api_requests for a in state["search_attempts"]), "selection rounds", state["selection_rounds"])
    show_evidence(state)
    show_skills(state)
    ready = state["status"] in (RunStatus.RETRIEVAL_COMPLETE, RunStatus.CANCELLED)
    show_confidence(state)
    if state.get("verification_result"):
        show_verification(state["verification_result"])
        if not state["publication_eligible"]:
            return 1
    if state["final_brief"]:
        print(state["report_exports"]["md"])
        if options.export_dir:
            for path in save(state["final_brief"], options.export_dir):
                print(path)
    calls = len(state["provider_usage"])
    print(f"Active time  {elapsed:.2f}s   LLM calls  {calls}")
    print(state["stop_reason"] or state["status"])
    if options.skills_smoke and not (state["skill_analysis"] and state["skill_analysis"].successfully_analysed):
        return 1
    return 0 if ready else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        sys.exit("Session ended.")
    except ValidationError:
        sys.exit("Check your request and backend configuration.")
