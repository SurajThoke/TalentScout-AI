"""Interactive Phase 4 demo. Only Gemini is contacted."""

import sys
from pathlib import Path
from time import perf_counter

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.common import RunStatus
from app.services.agent import AgentService


def main() -> int:
    service = AgentService()
    request = " ".join(sys.argv[1:]) or input("Hiring request > ")
    print("Assessing request with Gemini...")
    started = perf_counter()
    state = service.start(request)
    elapsed = perf_counter() - started
    thread = state["thread_id"]
    print(f"Run     {state['run_id']}\nThread  {thread}")
    while pause := service.pending(thread):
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
    ready = state["status"] == RunStatus.READY_FOR_SEARCH
    print(f"Active time  {elapsed:.2f}s   Gemini calls  {len(state['provider_usage'])}")
    print("Ready for search planning  " + ("Yes" if ready else "No"))
    return 0 if ready else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        sys.exit("Session ended.")
    except ValidationError:
        sys.exit("Check your request and backend configuration.")
