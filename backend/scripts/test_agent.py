"""Interactive Gemini and Adzuna retrieval demo."""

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
    titles = {o.posting.posting_id: o.posting.title for o in state["canonical"]}
    for keep in (True, False):
        group = [a for a in data.assessments if (a.classification == "relevant") == keep]
        for a in group[:3]:
            print(a.classification, a.score, json.dumps(titles[a.posting_id][:100]), a.explanation)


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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="One live search of up to five jobs")
    parser.add_argument("--offline-demo", action="store_true", help="Synthetic adaptive run without network")
    parser.add_argument("request", nargs="*")
    options = parser.parse_args()
    if options.offline_demo:
        return offline_demo()
    cfg = Settings()
    if options.smoke:
        cfg = cfg.model_copy(update=dict(target_postings=min(5, cfg.target_postings),
                                         min_relevant_postings=1, max_postings_per_run=min(5, cfg.max_postings_per_run),
                                         results_per_page=min(5, cfg.results_per_page),
                                         max_tool_calls=1, max_http_requests=1,
                                         max_selection_rounds=min(2, cfg.max_selection_rounds)))
    service = AgentService(cfg)
    request = " ".join(options.request) or input("Hiring request > ")
    print("Assessing request with Gemini...")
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
    ready = state["status"] in (RunStatus.RETRIEVAL_COMPLETE, RunStatus.CANCELLED)
    print(f"Active time  {elapsed:.2f}s   Gemini calls  {len(state['provider_usage'])}")
    print(state["stop_reason"] or state["status"])
    return 0 if ready else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        sys.exit("Session ended.")
    except ValidationError:
        sys.exit("Check your request and backend configuration.")
