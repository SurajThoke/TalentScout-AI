# Phase 13 · TalentScout AI workspace

The React application uses FastAPI for research, human review, streaming,
evidence and publication. A single tab tracks one current run. There is no
account, persistent history or automatic fallback to synthetic data.

## Local setup

Use Node 22.16+, Python 3.13 and the backend virtual environment described in
the repository README. Run each terminal from the repository root.

**Terminal 1, normal provider backend**

~~~powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10
~~~

**Terminal 2, frontend**

~~~powershell
Set-Location frontend
npm.cmd ci
$env:VITE_API_BASE_URL = "http://127.0.0.1:8000"
npm.cmd run dev -- --host 127.0.0.1
~~~

Open http://127.0.0.1:5173. Health checks are local. Starting normal
research consumes provider quota. Live Gemini verification is still pending.

### Offline browser walkthrough

Use these two terminals instead for the explicitly synthetic fixture.

~~~powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.offline_ui
~~~

~~~powershell
Set-Location frontend
$env:VITE_API_BASE_URL = "http://127.0.0.1:8013"
npm.cmd run dev -- --host 127.0.0.1
~~~

1. Confirm the Synthetic demo label. Enter **Hire a Python Developer** and
   select Start Research. Leave preferences at their defaults.
2. Answer **Bangalore**. Refresh while paused to test recovery.
3. Review the six-posting search plan. Approve it, or edit the minimum to
   four and approve changes. The provider fixture uses a fixed page size
   and window. Other roles, locations and page sizes are outside its scope.
4. Inspect the event log. Open the verified brief and compare the JSON and
   Markdown downloads. This fixture lacks disclosed pay and publication dates.
5. Inspect linked evidence and expand a check in Verification. A verified
   synthetic brief only demonstrates that the workflow ran.

The standalone script wraps the existing demo's mocked Gemini model and
Adzuna HTTP transport around the real FastAPI lifespan. It binds only to
loopback. Port 8013 on localhost is reserved for this demo. Never point the
normal backend at this origin. The script and provider mocks are separate
from the normal application entry point. Stop each server with Ctrl+C.
Restart Vite after switching API origins.

## Development checks

~~~powershell
Set-Location frontend
$env:VITE_API_BASE_URL = "http://127.0.0.1:8000"
npm.cmd run build
npm.cmd test
~~~

The build includes strict TypeScript checks on application and test files.
Playwright uses installed Chrome by default. Set BROWSER_CHANNEL to msedge
to use installed Edge. Tests start their own Vite and offline API on ports
5183 and 8013. Stop the manual demo first. No live provider is needed.
Set CAPTURE to 1 before testing to refresh the synthetic screenshots under
docs/screenshots. Ignore generated test output and local environment files.

For a partial-extraction check, run the following in a fresh PowerShell
window. The isolated backend gets one extraction call for two batches of
three postings. The acceptance test checks that the report displays 50%
coverage and explains why missing results cannot establish skill absence.
Close this shell afterward to leave the normal backend environment unchanged.

~~~powershell
Set-Location frontend
$env:SKILL_CALLS = '1'
$env:SKILL_BATCH_SIZE = '3'
npm.cmd run test -- tests/acceptance.spec.ts
~~~

The clear-request test supplies Bangalore in both the text and structured
location because the demo interpreter always omits location. The network
test toggles Chrome offline during plan review, then checks for a positive
replay cursor, one run ID and one retrieval. A separate salary test uses
the audited Python CLI fixture with synthetic pay to exercise the plot.
The normal offline walkthrough still exercises unavailable compensation.

Run the backend regression suite separately from the root.

~~~powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
~~~

## Architecture

~~~mermaid
flowchart LR
  Shell[Router and current session] --> Form[Research request]
  Form --> Client[Typed fetch client]
  Shell --> Run[useRun and TanStack Query]
  Run --> Client
  Run --> Events[Fetch SSE reader]
  Client --> API[Phase 12 FastAPI]
  Events --> API
  Run --> Review[Clarification and plan review]
  Review --> Client
  Shell --> Brief[Lazy market brief and charts]
  Brief --> Client
  Brief --> Evidence[Evidence explorer]
  Shell --> Audit[Verification audit]
  Audit --> Evidence
  Evidence --> Client
  Audit --> Client
~~~

- **main.tsx and App.tsx** provide QueryClient, React Router, reduced-motion
  policy, navigation and the tab session. Mobile navigation uses a modal
  HTML dialog with Escape support. The current request remains active when
  moving between views. Start another run after termination or cancellation.
- **pages/Workspace.tsx** validates the request, optional seniority, work
  mode, currency, role, location and industry. Examples only populate text.
  A retry of the same form body reuses its idempotency key while mounted.
  Starting another run replaces the previous run in this tab.
- **services/api.ts** centralizes bearer headers, scoped start keys, JSON,
  request timeout, cancellation and blob downloads. The schema types in
  src/schema.d.ts come from the actual backend. With the normal backend on
  port 8000, run `npm.cmd run schema` after API changes. See the
  [API contracts](api_and_streaming.md) for endpoints and event fields.
- **hooks/useRun.ts** loads authoritative status on refresh, polls active
  runs every two seconds and rechecks terminal sessions every 30 seconds.
  A run ID and capability are stored together in sessionStorage scoped by
  API origin. The client-session secret for idempotency is also tab-scoped.
  URL parameters contain only evidence filters. Invalid access, missing
  runs and expired sessions clear the local run and cached research.
- **components/Review.tsx** renders questions, suggestions and required
  flags from the pending interrupt. The current interrupt ID and answer
  array or approval object are sent as a Resume. Edits are limited to the
  fields the server permits. The server enforces final scope validation.
  After a conflict the client refreshes status and interrupt data.
- **services/stream.ts** incrementally decodes UTF-8 and assembles complete
  SSE frames, including multiline data and comments. Each stream has an
  AbortController. Cleanup aborts outstanding reads. A delayed initial
  connection avoids a redundant development StrictMode connection.
  The last accepted sequence drives Last-Event-ID. Duplicate frames are
  dropped. A gap or reset discards incomplete history and reloads the
  snapshot before following from its latest sequence. Reconnect delay
  grows from 500 ms to 10 seconds. A terminal event ends the reader.
- **pages/Live.tsx** maps actual node events to stage labels. The browser
  keeps up to 1,000 events and exposes chronological filtering and optional
  auto-scroll. Retry counts are derived from adaptive retry events and
  become unavailable if history is incomplete. Batch attempts include
  retries and may exceed planned batches. Connection state is independent
  of research success. Cancellation remains cooperative.
- **pages/Brief.tsx and components/Analytics.tsx** load the eligible report
  lazily. Completion time comes from the terminal snapshot. The API has
  no separate report generation timestamp. The research reference time
  appears in notes. Sample counts, evidence confidence, provisional outlook
  and limitations come from MarketBrief. Recharts ranks employers, titles,
  locations and skills and shows posting age. Tables provide textual values.
  The salary plot needs all five statistics and a nonzero spread. Estimates
  stay separate. Missing statistics display N/A. Skill filters use backend
  classifications and successful extraction denominators.
- **pages/Inspect.tsx** reads evidence in pages of 100, then searches the
  matching set locally and displays ten records at a time. Metric and
  dimension filters go to the server. Linked evidence IDs narrow results.
  Posting IDs, excerpts and allowlisted HTTP(S) links are expandable.
  The audit joins claims and checks by claim ID. Filter by status, severity
  or category and compare reported and expected values. Consistency checks
  cannot establish candidate supply, factual accuracy or hiring outcomes.
- **Exports** require a completed run and an eligible verified MarketBrief.
  JSON and Markdown use protected downloads with safe filenames and
  temporary object URLs. Print styles remove application controls. The
  backend remains the publication authority.

## Design and accessibility

The Tailwind v4 theme and CSS variables define midnight navy, indigo, teal,
canvas, card surfaces, muted text, spacing, borders and shadows. Inter is
served locally. The magnifier and signal artwork are original SVGs. Lucide
icons accompany text. The shared shadcn-style button and native form,
disclosure, progress and dialog elements preserve keyboard operation.
Motion handles page, drawer and status transitions. Reduced-motion settings
suppress nonessential movement. Status regions, labels and text equivalents
keep meaning independent of color.

The rail switches to a drawer at 960 px. Below 680 px forms and report
columns stack. Browser checks cover 1440, 1024, 768 and 390 CSS pixels.
The screenshots show the synthetic API at desktop and phone widths.

## Operational limits

Use one API worker. Restarts and retention cleanup invalidate capabilities.
sessionStorage is accessible to scripts on the frontend origin. Use trusted
origins, HTTPS and appropriate access controls outside local development.
VITE_API_BASE_URL is public and baked into the build. Set it to the intended
backend origin before building, configure exact ALLOWED_ORIGINS on FastAPI
and serve the SPA with history fallback for deep links. Never put provider
keys into Vite variables. No deployment is included.

Very large reports can take time to download. Verification and filtered
evidence sets are held in browser memory. The browser cannot recover dropped
event detail beyond the server replay window. A refresh restores the run
and pending questions, not unsent text or a durable research archive.
