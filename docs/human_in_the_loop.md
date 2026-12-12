# Phase 4 intake and clarification

```mermaid
flowchart TD
    START --> begin --> intake
    intake -->|unclear| prepare
    intake -->|ready| finalize
    intake -->|failed| END
    prepare --> clarify["clarify - interrupt and resume"]
    clarify --> reassess
    reassess -->|unclear and rounds left| prepare
    reassess -->|unclear at limit| unresolved
    reassess -->|ready| finalize
    reassess -->|failed| END
    unresolved --> END
    finalize --> plan --> review{Approval enabled?}
    review -->|yes| approve --> retrieval
    review -->|no| retrieval
    approve -->|cancel| END
```

## State and decisions

- **begin** records run and intake start events and switches created to running.
- **intake** combines extraction and uncertainty flags in one Gemini structured
  call. Separate calls would add another model round trip to the observed
  18-31 second latency. The prompt treats JSON input as untrusted data.
  Interpretation requires role, location, country and ambiguity keys, allowing
  null values for unknown criteria. Only hiring fields enter HiringRequest.
- **prepare** commits awaiting_clarification, increments the round and records
  the request and pause. The preceding assessment already saved the questions.
- **clarify** builds the interrupt from saved data. LangGraph replays this node
  on resume. No external calls or event writes occur before interrupt returns.
  A validated exchange enters history and the status returns to running.
- **reassess** merges direct answers or interprets semantic answers in context.
  Only targeted fields and explicit, text-grounded role or location corrections
  may change. Updating geography also revisits the country. The latest history
  entry records whether all material issues were resolved.
- **finalize** validates ResearchReadyRequest and records the country currency
  default when needed. Only AgentService(intake_only=True) stops at ready_for_search.
  See [plan approval](search_and_tool_calling.md) for the second interrupt.
- **unresolved** stops with a warning when material ambiguity persists. A
  provider failure goes directly to END with failed and a sanitized error.

Both assessments use the same deterministic router. A clear request wins even
on the last round. Otherwise ask while below MAX_CLARIFICATION_ROUNDS (default
2, configurable from 1 to 5). The graph recursion limit is 128. Future search
broadening retries concern insufficient results and have a separate counter.

## Clarification policy

Ask about the discipline for a generic title, or the geography for missing,
remote-only or ambiguous locations. Accept explicit state and country scopes.
Optional preferences never trigger questions. Questions use field templates,
round-specific IDs and optional model suggestions. Free text is accepted.
The country and default currency table in app/agent/policy.py limits supported
markets. It does not verify city boundaries or provider coverage. Unknown codes
need clarification. No fallback to the configured default search country occurs.

Clear intake costs one model invocation. Simple answers such as Civil Engineer
or a known place and recognized vague replies cost zero additional calls.
Experience requirements followed by "in" and a known place can also be parsed
locally. New constraints quoted from an answer are appended to existing ones.
Other answers use one structured invocation per round. Malformed responses
allow one correction per interpretation, with SDK retries disabled for this
path. Timeouts, authentication, quota and configuration errors stop immediately.
Provider usage counts invocation attempts and measures elapsed time. Event
sequence slots suppress replay duplicates. Events use trusted templates.
Raw model responses, settings and credentials stay outside graph state.
User text and answers are retained, so avoid entering secrets.

## Checkpoint lifecycle

One AgentService owns a compiled graph, a typed MessagePack allowlist and
InMemorySaver. Each start creates independent run and thread UUIDs. Keep the
same service instance. Process restarts lose all checkpoints. Workers cannot
share them. A production API will need owner authorization, retention controls
and a shared store. Thread IDs are lookup keys only.

```python
from app.services.agent import AgentService

service = AgentService()
state = service.start("Engineer, Texas")
thread = state["thread_id"]
pause = service.pending(thread)
if pause:
    question = pause["payload"]["questions"][0]
    if question["target_field"] == "job_role":
        state = service.resume(thread, [
            {"question_id": question["question_id"], "answer": "Civil Engineer"}
        ])
print(service.status(thread))
```

The interrupt JSON contains interrupt_type, run_id, thread_id,
clarification_round, hiring_request and payload. The payload is a
ClarificationResult with explanation, questions, clarification_required and
missing_or_ambiguous_fields. Each question has question_id, question,
target_field, required and suggested_answers.

Resume checks the actual snapshot interrupts under a nonblocking thread lock.
ClarificationExchange rejects stale, duplicate, blank or missing required
answers before dispatch. Omit unanswered optional items. The service sends
Command(resume=validated) with the original configurable.thread_id. Invalid
submissions leave the existing pause intact. Inspect service.snapshot(thread)
for checkpoint details or service.state(thread) for current channel values.

## Run from the repository root in PowerShell

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts\test_agent.py "Data Analyst, Bangalore"
.\.venv\Scripts\python.exe scripts\test_agent.py "Engineer, Texas"
```

Only the CLI commands use the configured Gemini credentials. Try answering
"Any good engineer" followed by "Civil Engineer". Active time excludes time
spent waiting at the keyboard. Approved searches use Adzuna credentials.
