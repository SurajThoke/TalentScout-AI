# Phase 12 research API and streaming

Run one Uvicorn worker. All checkpoints, capabilities, events and reports live
in memory. Restarting, hot reload or switching workers loses access. The API
enables the existing skills and report stages and stops on failed retrieval.
CLI defaults are unchanged. The existing approval setting defaults to true.
Live Gemini verification remains pending due to quota availability.

## PowerShell from the repository root

~~~powershell
Set-Location backend
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest -q tests/test_api.py::test_live_stream
.\.venv\Scripts\python.exe -m scripts.demo_api
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10
~~~

The demo uses TestClient, synthetic Gemini responses, a mocked Adzuna
transport and deterministic report generation. It drives the real graph
through both pauses, replays actual events and compares the audited report
to the downloaded JSON. It also downloads Markdown in memory. The loopback
test uses Uvicorn and reads SSE while a provider is still blocked. Neither
requires keys. The last command starts the normal backend. Health and
OpenAPI are local. Starting a normal run uses configured providers and quota.
There is no synthetic HTTP switch.

## Ownership and execution

~~~mermaid
flowchart LR
    UI[Phase 13 fetch client] -->|POST, GET| API[FastAPI]
    API --> M[Loop-owned run manager]
    M -->|to_thread| G[Shared compiled graph]
    G <--> C[InMemorySaver per private thread]
    G --> L[Shared provider concurrency and skill limiter]
    L --> P[Gemini and Adzuna]
    G -->|thread-safe node notifications| J[Per-run bounded journal]
    M --> J
    J -->|SSE replay and follow| UI
    G --> V[Existing verification and export policy]
    V --> M
~~~

Start with POST /api/v1/runs. Only this creation response contains the
random bearer capability. Treat it as a password. Keep it in memory or
sessionStorage for tab refresh, clear it on expiry, and avoid analytics,
logs, URLs and referrers. Use HTTPS outside localhost. To safely retry a
start, generate a secret X-Client-Session with crypto.randomUUID() and a
separate Idempotency-Key for the operation. Keep both secret. Repeating
both headers with the same normalized request returns the retained run and
capability. Changed input conflicts. Without the pair each start is new.
Use a fresh session per client. No account or recovery mechanism exists.

Example request body (the only required field is original_request)

~~~json
{"original_request":"Hire a Python Developer","work_mode":"remote","preferred_currency":"INR"}
~~~

HiringRequest also supports job_role, location, country_code, seniority,
industry, required_skills and additional_constraints. Aliases request, role
and currency are accepted. Explicit criteria take precedence at intake.
Unknown fields are rejected. An abbreviated 202 response looks like this.

~~~json
{"run_id":"<uuid>","url":"/api/v1/runs/<uuid>","status":"running","latest_sequence":1,"capability":"<secret>"}
~~~

Use Authorization: Bearer <secret> for **every** operation below. Paths
are relative to the returned url. GET /api/health remains public.

| Method | Suffix | Response |
| --- | --- | --- |
| GET | empty | Snapshot with timestamps, wall time including pauses, stage, sequence, counts, pending type, availability and reason |
| GET | /events | text/event-stream with optional Last-Event-ID |
| GET | /interrupt | Pending with interrupt_id, interrupt_type, payload, allowed_actions, editable_fields, limits and clarification_round |
| POST | /resume | 202 Snapshot after matching and validating a pending interrupt |
| POST | /cancel | 202 Snapshot after requesting cancellation |
| GET | /evidence | EvidencePage with total, offset and items. Filter by metric_id, evidence_id, posting_id or dimension (metric prefix). Default offset 0 and limit 20, maximum 100 |
| GET | /verification | VerificationResult with inspected, passed, failed, unverified, issues, checks, history, limitations and eligibility |
| GET | /report | Final MarketBrief including generation, evidence, confidence, limitations, run_notes and verification |
| GET | /export/json | Same audited JSON as an attachment |
| GET | /export/markdown | Markdown attachment from the same brief |

Evidence may be partial before completion or after cancellation. References
use the existing normalized public URLs and excerpts. Verification describes
consistency with collected evidence. Its counts do not estimate real-world
accuracy. Only completed runs with an eligible audit, no unresolved blocking
issues and a matching digest can serve a report or export. Download names
use a sanitized role and server-generated UUID. No paths are accepted.

## Human review

~~~mermaid
stateDiagram-v2
    created --> running
    running --> awaiting_clarification
    awaiting_clarification --> running: answers
    running --> awaiting_plan_approval
    awaiting_plan_approval --> running: approve, edit or reject
    running --> completed: eligible audit
    running --> failed: failure or blocked audit
    running --> cancelled: rejected plan
    running --> cancelling
    awaiting_clarification --> cancelling
    awaiting_plan_approval --> cancelling
    cancelling --> cancelled: worker stopped
~~~

Fetch /interrupt after the interrupt event or a paused snapshot. For
clarification render payload.questions with question_id, question,
target_field, required and suggested_answers. Send the current interrupt_id
and one free-text answer for each required question to /resume.

~~~json
{"interrupt_id":"<current>","response":[{"question_id":"1-location","answer":"Bangalore"}]}
~~~

For plan_approval the payload is the complete SearchPlan. Approve as follows.

~~~json
{"interrupt_id":"<current>","response":{"approved":true}}
~~~

For edits also send response.edited_plan as the complete returned plan with
only target_postings, min_relevant_postings or max_age_days changed within
the supplied limits. Reject with approved false and optional feedback.
POST /cancel works during either pause. Each accepted resume consumes the
interrupt atomically and uses Command(resume=...) on the original checkpoint
thread. A 409 requires refreshing the snapshot. Cancellation stops new work
at graph and provider boundaries. Already submitted calls may finish.
A paused run cancels immediately. Otherwise wait for cancelled before
assuming the worker stopped. Shutdown signals cancellation and waits up to
30 seconds for workers. Python cannot forcibly stop an in-flight SDK call.

## Fetch streaming and recovery

Use fetch with Authorization and AbortController. Native EventSource cannot
set the bearer header. Allow the exact frontend origin via ALLOWED_ORIGINS
(JSON array, defaults include localhost and 127.0.0.1 on port 5173).
Disable response buffering at any reverse proxy. Example wire frame with
illustrative identifiers and timestamp follows. The empty line terminates it.

~~~text
id: 1
event: run_started
data: {"event_id":"<uuid>","run_id":"<uuid>","sequence_number":1,"timestamp":"2026-12-13T00:00:00Z","event_type":"run_started","node_name":"run","message":"Research started.","duration_seconds":null,"metadata":null}

~~~

Decode UTF-8 incrementally, buffer partial frames across chunks and ignore
comment lines beginning with a colon. Heartbeats carry no sequence. Use
sequence_number for ordering, including parallel batches. Batch attempts
include recovery, so the finished count can exceed the initial plan.
Node start and end hooks bracket work. Domain summaries arrive when the
node returns. The journal sequence is independent of checkpoint event slots.

1. Fetch the status snapshot after refresh. Request /events with Last-Event-ID
   set to the last fully applied numeric id, or omit for retained history.
2. Apply frames in order. Retry interrupted connections with bounded backoff.
   Each subscriber has its own cursor. Disconnects leave execution untouched.
3. On event reset with data {"snapshot_required":true}, discard stale progress,
   fetch status and any pending interrupt, then reconnect from latest_sequence.
   A cursor ahead of the server conflicts. Never restart research to reconnect.
4. On run_completed, run_failed or run_cancelled fetch the final snapshot and
   stop reconnecting. A terminal stream closes after replay.

## Phase 13 types

GET /openapi.json and /docs expose request and response contracts. Generate
types from a running backend if the npm registry is available. Run in a
second PowerShell window. This optional command writes only to the temp folder.

~~~powershell
npx --yes openapi-typescript http://127.0.0.1:8000/openapi.json -o "$env:TEMP\talentscout-api.d.ts"
~~~

~~~ts
import type { components } from "./talentscout-api"
type API = components["schemas"]
type Status = API["Snapshot"]["status"]
type Pause = API["Pending"]
type Reply = API["Resume"]
type EventData = API["PublicExecutionEvent"]
type Kind = EventData["event_type"]
type Report = API["MarketBrief"]
type Audit = API["VerificationResult"]
type Failure = API["Problem"]
~~~

The SSE media schema uses x-event-data for the JSON data object.
Reset is a transport signal outside ExecutionEventType.

## Limits and errors

| Environment setting | Default |
| --- | --- |
| MAX_ACTIVE_RUNS | 2 executing, paused runs release their slot |
| MAX_RETAINED_RUNS | 20 including paused and terminal |
| STARTS_PER_HOUR | 20 per process in a rolling hour |
| MAX_REQUEST_CHARS | 4000 combined hiring fields or answer text |
| MAX_RUN_EVENTS | 1000 per journal |
| RETENTION_MINUTES | 60 since completion or unanswered pause |
| HEARTBEAT_SECONDS | 15 |
| PROVIDER_CONCURRENCY | 2 shared provider calls |

POST bodies are capped at 64 KiB including chunked requests. Existing tool,
HTTP, correction and skill budgets remain in force. The compiled graph shares
the skill limiter across runs. Cleanup checks every 15 seconds, cancels
abandoned pauses, and drops expired entries and their checkpoint threads.
Active workers are excluded. A bounded list of recently expired IDs returns
410, older IDs return 404. Capacity is rejected until slots are available.
Public creation can consume the shared quota. Restrict access at the proxy
and add production authentication and abuse controls before public exposure.
CORS only controls browser access.

~~~json
{"code":"stale_interrupt","message":"No matching pending interrupt.","run_id":"<uuid>","retryable":false}
~~~

Errors use Problem. Expect 401 for missing credentials, 403 for invalid
capability, 404 for unknown runs, 409 for lifecycle or publication conflicts,
410 for recent expiry, 413 for body size, 422 for invalid fields, 429 for
capacity, 503 during shutdown and 500 for internal failures. Asynchronous
failures appear in Snapshot.reason after the original 202. Provider
rate_limit, timeout and unavailable can be retryable. Check configuration
or authentication failures with the operator. Do not retry a start blindly.
