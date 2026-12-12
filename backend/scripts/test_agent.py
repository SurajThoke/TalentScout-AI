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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="One live search of up to five jobs")
    parser.add_argument("request", nargs="*")
    options = parser.parse_args()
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
    print("Initial sample only. Relevance, salary verification and market coverage remain unassessed.")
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
