# TalentScout AI

Evidence-driven intelligence. Smarter hiring decisions.

The [Phase 13 research workspace](docs/frontend_architecture.md) connects React
to FastAPI for human review, live activity, audited briefs and evidence inspection.
The local offline walkthrough runs without provider keys.

### Phase 14 offline evaluation

Local checks passed on 13 December 2026. The backend passed 348 tests, Playwright
passed 14 tests, and 43/43 synthetic scenarios passed. These included 56/56
numerical assertions and 12/12 isolated corruptions detected, with zero false
positives on one valid control. The large fixture covered 250 postings in 20 batches.
These results describe the tested fixtures only. A separate live Python Developer
smoke verified Gemini tool selection, Adzuna retrieval, skill extraction on five
postings and a deterministic brief. GitHub Actions awaits a hosted run.

[Reproduce](evaluations/README.md) · [Results](evaluations/reports/evaluation_report.md) ·
[Methodology and security](docs/evaluation_methodology.md) ·
[Assessment traceability](docs/assessment_traceability.md)

### Workspace preview

These Chrome captures use **synthetic provider data**. They demonstrate the
interface and workflow only.

![Desktop research workspace with synthetic mode enabled](docs/screenshots/workspace-1440.png)

| Screen | Desktop | Phone |
| --- | --- | --- |
| Research | [1440 px](docs/screenshots/workspace-1440.png) | [390 px](docs/screenshots/workspace-390.png) |
| Clarification | [1440 px](docs/screenshots/clarification-1440.png) | [390 px](docs/screenshots/clarification-390.png) |
| Plan review | [1440 px](docs/screenshots/plan-1440.png) | [390 px](docs/screenshots/plan-390.png) |
| Activity | [1440 px](docs/screenshots/activity-1440.png) | [390 px](docs/screenshots/activity-390.png) |
| Market brief | [1440 px](docs/screenshots/brief-1440.png) | [390 px](docs/screenshots/brief-390.png) |
| Evidence | [1440 px](docs/screenshots/evidence-1440.png) | [390 px](docs/screenshots/evidence-390.png) |
| Audit | [1440 px](docs/screenshots/audit-1440.png) | [390 px](docs/screenshots/audit-390.png) |

### Backend workflow

[Phase 12](docs/api_and_streaming.md) exposes the checkpointed research graph
over FastAPI with bearer-protected runs, human review, replayable SSE and
audited downloads. Use one backend worker. Restarting clears all runs.
From `backend`, run `.\.venv\Scripts\python.exe -m scripts.demo_api` for the
offline synthetic HTTP walkthrough.

```mermaid
flowchart LR
    Client -->|fetch| API[FastAPI]
    API --> Runs[Run manager]
    Runs --> Graph[LangGraph worker]
    Graph <--> Memory[Per-thread checkpoints]
    Graph --> Audit[Verification]
    Audit -->|eligible| Downloads[JSON and Markdown]
    Graph --> Journal[Run journal]
    Journal -->|SSE| Client
```

The [research CLI](docs/search_and_tool_calling.md) uses Gemini and Adzuna.
[Phase 6](docs/adaptive_search_and_data_quality.md) produces traceable, filtered evidence.
[Phase 7](docs/analytics_methodology.md) calculates demand, compatible annual salary
statistics and metric evidence locally. [Phase 8](docs/skill_intelligence.md) adds optional Gemini skill
extraction and posting-level evidence. The [live verification notes](docs/evaluation_methodology.md#live-verification)
distinguish tool selection from successful skill extraction.

[Phase 9](docs/confidence_and_hiring_outlook.md) assesses evidence strength per
metric and records a provisional hiring outlook locally. It runs with or without
skill extraction. Demand data alone leaves actual hiring difficulty unknown.
[Phase 10](docs/report_generation.md) produces an evidence-backed customer brief,
with structured Gemini synthesis and a deterministic fallback.
[Phase 11](docs/evidence_verification.md) audits each candidate locally before
publication. Failed candidates get one correction and one fallback at most.
The CLI exposes unverified interpretations separately. Run offline from the repository root.

~~~powershell
Set-Location backend
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe scripts\test_agent.py --report-demo
Set-Location ..
~~~

The demo writes UTF-8 JSON and Markdown to `backend/reports/synthetic`.
For an interactive run add `--export-dir reports/real` to the research CLI.
`--deterministic` disables only report synthesis. Earlier live stages still need credentials.

Run the offline confidence demo from the repository root with mocked providers.

~~~powershell
.\backend\.venv\Scripts\python.exe backend\scripts\test_agent.py --confidence-demo
~~~

Run the 250-posting synthetic graph from the repository root.

~~~powershell
.\backend\.venv\Scripts\python.exe backend\scripts\test_agent.py --skills-demo
~~~

For live extraction add --skills to the research CLI or set SKILLS_ENABLED=true.
Use --skills-smoke for up to five real postings and at most one skill call.
Intake, planning and search selection also consume Gemini quota. Configure the
skill request and token limits in backend/.env before running live.

Run the synthetic offline walkthrough from the repository root after backend setup.

```powershell
.\backend\.venv\Scripts\python.exe backend\scripts\test_agent.py --offline-demo
.\backend\.venv\Scripts\python.exe backend\scripts\test_agent.py --analytics-demo
```

The first command exercises the graph with mocked providers. The second times
the deterministic services on 300 synthetic postings. Neither accesses live job
data. Live runs show N/A when employer disclosure, pay period or currency
cannot be established. See the methodology for settings and denominators.

## Local setup (PowerShell)

Use Node 22.16+ and Python 3.13. Start both terminals in the repository root.

### Terminal 1 - API

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Check http://127.0.0.1:8000/api/health for `{"status":"ok"}`.

### Terminal 2 - frontend

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open http://localhost:5173. The page checks the API on load, every 30 seconds
and when you select the connection indicator. To test without live provider
calls, follow the [offline browser walkthrough](docs/frontend_architecture.md#offline-browser-walkthrough).

## Configuration

Defaults work locally. Merge settings from the relevant .env.example into
.env in the same directory and restart the server. Preserve existing values.

- Frontend VITE_API_BASE_URL is the API origin without /api. Vite exposes
  VITE_ variables to the browser. Never place secrets there.
- Backend ALLOWED_ORIGINS is a JSON array of frontend origins including
  scheme and port. Keep Gemini and Adzuna credentials in backend/.env.
- Tailwind v4 runs through @tailwindcss/vite. Theme colors are in
  frontend/src/index.css. The local shadcn-style button lives in components/ui.

## Live provider checks

1. Create a key in [Google AI Studio](https://aistudio.google.com/apikey)
   for a free-tier project. Set `GOOGLE_API_KEY` (legacy `GEMINI_API_KEY` also
   accepted) and `GEMINI_MODEL`. Choose a [free-tier model](https://ai.google.dev/gemini-api/docs/pricing)
   supporting structured output and function calling. Leave billing disabled.
2. [Register with Adzuna](https://developer.adzuna.com/) and copy the application
   ID and key into `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`. Verify the two-letter
   country code in the [interactive API reference](https://developer.adzuna.com/activedocs)
   for [job search](https://developer.adzuna.com/docs/search). The checks use
   IN and US independently of `DEFAULT_COUNTRY`.
3. From backend run any of these commands.

```powershell
.\.venv\Scripts\python.exe scripts/check_apis.py --gemini
.\.venv\Scripts\python.exe scripts/check_apis.py --adzuna
.\.venv\Scripts\python.exe scripts/check_apis.py --all
```

Each full run requests three Gemini responses and two search pages of up to
five jobs each, plus any retries. Check account quotas before repeating.
The checks use synthetic prompts and local addition, without Search grounding.
No checks run at startup. Exit code 1 indicates a failed capability.
Empty coverage or absent salaries produce warnings. Salary fields can be
estimates. URL availability counts Adzuna redirect links.

### Backend settings

See [the example](backend/.env.example) for defaults. Process variables override
the backend file. Timeouts are in seconds.

| Variables | Use |
| --- | --- |
| LLM_TEMPERATURE, LLM_TIMEOUT, LLM_MAX_RETRIES | Sampling (0–2, ignored by fixed-sampling models), timeout (1–180), SDK retries (0–5) |
| ADZUNA_BASE_URL, DEFAULT_COUNTRY | Restricted to the official HTTPS API base to protect credentials, plus the default search market |
| REQUEST_TIMEOUT, HTTP_MAX_RETRIES | HTTP timeout (1–120), additional transient attempts (0–5), waits capped at 10 seconds |
| TARGET_POSTINGS, MIN_RELEVANT_POSTINGS, MAX_POSTINGS_PER_RUN | Target 100, minimum 50 relevant, hard cap 300 |
| REQUIRE_PLAN_APPROVAL | true pauses before retrieval. false skips only plan review |
| RESULTS_PER_PAGE, MAX_AGE_DAYS | 25 jobs, example window 90 days, fallback 30 days |
| INITIAL_TOOL_CALLS, MAX_TOOL_CALLS, MAX_SELECTION_ROUNDS, MAX_HTTP_REQUESTS | 8 initial searches, 16 total, 4 model selection turns, 24 Adzuna requests including retries |
| MAX_SEARCH_RETRIES, BATCH_SIZE, LOG_LEVEL | Up to two adaptive retries, future batch size and logging verbosity |
| RELEVANCE_THRESHOLD, BORDERLINE_THRESHOLD, NEAR_DUPLICATE_THRESHOLD, RELEVANCE_WEIGHTS | 70, 50, 0.90 and five positive JSON weights |

For access errors check key validity, project permissions and model access.
For 400 or 404 verify market and parameters. For 429 wait for quota recovery.
For timeouts check outbound HTTPS and proxy settings. Keep .env untracked.
Adzuna authenticates in the query string. Disable URL capture in proxies and
tracing, avoid sharing raw tracebacks, and rotate exposed keys.

## Interactive search

Configure GOOGLE_API_KEY, GEMINI_MODEL, ADZUNA_APP_ID and ADZUNA_APP_KEY in
backend/.env. Existing settings override new defaults. From the repository root
run either live command in PowerShell. Both consume provider quota.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe scripts\test_agent.py --smoke "Data Analyst, Bangalore"
.\.venv\Scripts\python.exe scripts\test_agent.py "Engineer, Texas"
```

Smoke mode caps collection at five jobs, one search, one HTTP request and
two selection turns. Answer any clarification, then use a to approve, e to
edit thresholds and approve, or c to cancel. Leave edits blank to keep values.
Use the same CLI process throughout. Checkpoints live in memory.

## Verification

Run the synthetic audit and corruption demonstrations from backend with no keys.

~~~powershell
.\.venv\Scripts\python.exe scripts\test_agent.py --verification-demo
.\.venv\Scripts\python.exe scripts\test_agent.py --adversarial-demo
~~~

From backend run `.\.venv\Scripts\python.exe -m pytest -q` and
`.\.venv\Scripts\python.exe -m pip check`.
From frontend run `npm.cmd run build` for type checking and a production build.
