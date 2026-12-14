# TalentScout AI

**Turn a hiring request into a market brief with traceable evidence.**

TalentScout AI is a **technical assessment prototype** for evaluating a research workflow. Its recommendations require human review.

**Data source.** Live vacancy and salary data come from [The Adzuna API](https://www.adzuna.co.uk/). TalentScout AI calculates the statistics and generates the commentary. Offline examples and demonstration screenshots use synthetic data.

Review the [Adzuna API terms](https://developer.adzuna.com/docs/terms_of_service) before using or sharing results. Commercial analysis requires written agreement. Attribution alone does not authorize redistribution. Keep live reports private pending clearance, including excerpts, vacancy links and derived statistics.

A customer success manager needs to know which job titles to search, what employers are advertising and whether the available salary data supports a recommendation. A broad search can mix different roles, duplicate listings and estimated pay. TalentScout AI asks for missing details, puts the search plan in front of the user and ties each reported measure to the postings behind it.

[Run locally](#run-locally-on-windows) · [Sample scenarios](#sample-scenarios) · [Architecture](#architecture) · [Evaluation](#evaluation) · [Screenshots](#screenshots)

## What a reviewer can inspect

| Decision | How the application supports it |
| --- | --- |
| Which role and market should we research? | Intake identifies ambiguity. The user answers focused questions, then reviews titles, geography and collection limits before retrieval. |
| Is the sample usable? | The model requests Adzuna searches through a bound tool. Python checks the scope and budgets, resolves duplicates, scores relevance and can request another search within the approved plan. |
| What should we discuss with the hiring manager? | The brief shows demand, employer distribution, posting freshness, salary disclosure and skills. It separates required and preferred mentions and explains confidence for individual findings. |
| Can we defend a recommendation? | The evidence explorer links metrics to supporting postings and excerpts. A local audit can correct, regenerate or block a brief. The activity view streams node progress, warnings and pauses. |

For example, a customer may ask for a salary range when only provider estimates are available. The manager can show disclosure coverage, explain why the application withheld a benchmark and ask for comparable employer offers before recommending a range.

## Run locally on Windows

Use **Python 3.13**, **Node.js 22.16+** with npm, and PowerShell. Start each terminal in the repository root. The commands call the virtual environment directly, so PowerShell script activation is optional.

### 1. Install once

```powershell
py -3.13 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if (!(Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
if (!(Test-Path frontend\.env)) { Copy-Item frontend\.env.example frontend\.env }
Set-Location frontend
npm.cmd ci
```

If the Python launcher is unavailable, use `python -m venv backend\.venv` after confirming `python --version` reports 3.13. Choose either the offline walkthrough or the live configuration below.

### 2A. Try the interface without API keys

This mode runs the application with scripted model responses and synthetic Adzuna records. It supports a fixed Python Developer scenario. Use fresh terminals without provider environment overrides.

**Terminal 1**

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.offline_ui
```

**Terminal 2**

```powershell
Set-Location frontend
$env:VITE_API_BASE_URL = "http://127.0.0.1:8013"
npm.cmd run dev -- --host 127.0.0.1
```

Open [the workspace](http://127.0.0.1:5173), confirm the synthetic demo label and enter **Hire a Python Developer**. Select **Start Research**, answer **Bangalore**, and approve the six-posting plan. Open the brief, inspect an evidence link and expand a verification check. This demonstrates the review workflow without measuring live provider behavior.

### 2B. Configure live research

Stop the demo servers and open fresh terminals to clear the temporary Vite override. Obtain an application ID and key from [Adzuna](https://developer.adzuna.com/) and credentials for one model provider, [Groq](https://console.groq.com/keys) or [Google AI Studio](https://aistudio.google.com/apikey).

Edit the matching entries in `backend/.env`. The [backend template](backend/.env.example) defaults to Gemini and a larger search. For the tested Groq model `openai/gpt-oss-120b` and a low-quota run, use the following profile and fill the three blank credential fields locally. Preserve any values already configured.

```dotenv
LLM_PROVIDER=groq
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-120b
ADZUNA_APP_ID=
ADZUNA_APP_KEY=

GROQ_REQUESTS_PER_MINUTE=30
GROQ_REQUESTS_PER_DAY=1000
GROQ_TOKENS_PER_MINUTE=8000
GROQ_TOKENS_PER_DAY=200000
GROQ_MIN_INTERVAL=2
GROQ_MAX_OUTPUT_TOKENS=2000

REQUIRE_PLAN_APPROVAL=true
TARGET_POSTINGS=25
MIN_RELEVANT_POSTINGS=15
MAX_POSTINGS_PER_RUN=50
MAX_SEARCH_RETRIES=1
MAX_AGE_DAYS=30
RESULTS_PER_PAGE=25
SKILL_BATCH_SIZE=5
SKILL_MAX_CONCURRENCY=1
ENABLE_PARALLEL_SKILL_EXTRACTION=false
SKILL_MAX_ESTIMATED_INPUT_TOKENS=3000
SKILL_MAX_OUTPUT_TOKENS=2000
REPORT_LLM=true
REPORT_CALL_BUDGET=2
```

For Gemini, set `LLM_PROVIDER=gemini`, `GOOGLE_API_KEY` and `GEMINI_MODEL` to an accessible model supporting tool calls and structured output. Adzuna is required for live retrieval with either provider. The FastAPI run manager enables skill analysis and reports even though the standalone graph settings default to disabled. `REPORT_LLM=false` selects deterministic report writing.

Set `VITE_API_BASE_URL=http://127.0.0.1:8000` in [the frontend configuration](frontend/.env.example) copied to `frontend/.env`. The default CORS allowlist covers localhost and 127.0.0.1 on port 5173. If ports change, update `ALLOWED_ORIGINS` in the backend and the frontend base URL as appropriate. Restart both servers after changes.

**Keep credentials server-side.** Vite variables are visible to the browser. Keep local environment files, bearer capabilities and raw request logs out of Git. Adzuna authenticates through query parameters. Review exports for private request text before sharing them.

**Terminal 1 — API**

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — client**

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Set-Location frontend
npm.cmd run dev -- --host 127.0.0.1
```

Open [TalentScout AI](http://127.0.0.1:5173) and [FastAPI's interactive API reference](http://127.0.0.1:8000/docs). Health checks confirm API availability only. Optional live diagnostics consume quota. From `backend` run `.\.venv\Scripts\python.exe scripts\check_apis.py --groq --adzuna` or substitute `--gemini`. The model checks cover text, structured extraction and execution of a model-selected addition tool.

## Sample scenarios

Use the live workspace for these two examples. Leave optional preferences unset unless the customer specified them. Selecting an example fills the request box. Select **Start Research** to begin.

| Scenario | Request and interaction | What to inspect |
| --- | --- | --- |
| Clear request | Enter **Data Analyst in Bangalore, India**. Confirm the role, Bangalore market and INR when reviewing the plan. Approve or edit the permitted thresholds. | A clear interpretation should proceed directly to plan review. Compare unique relevant postings with the number of usable salary disclosures. Inspect the excerpts supporting a skill. |
| Ambiguous request | Enter **Engineer in Texas**. Answer the role clarification with **Software Engineer**. Keep Texas statewide, confirm US and USD, review proposed equivalents and approve. | Check that clarification precedes retrieval. Inspect state evidence, excluded disciplines, retry reasons and the final stop reason. A city-only label may lack enough evidence to confirm Texas. |

The approval screen permits changes to target size, minimum relevant postings and posting age. Cancel and restart for a different role or market. Download each brief before replacing the active run in the same tab.

**CLI alternative.** Run either command from the root instead of duplicating the browser search. Answer questions at the prompt, then use `a` to approve, `e` to edit and approve, or `c` to cancel. Each invocation consumes live quota.

```powershell
.\backend\.venv\Scripts\python.exe backend\scripts\test_agent.py --skills --export-dir samples\clear_request "Data Analyst in Bangalore, India"
.\backend\.venv\Scripts\python.exe backend\scripts\test_agent.py --skills --export-dir samples\ambiguous_request "Engineer in Texas"
```

### Saved outputs

**[Synthetic assessment samples](samples/README.md)** exercise the real graph with scripted providers and invented vacancies. They demonstrate workflow behavior only. Acceptance in place of live reports requires assessment-team approval.

| Synthetic scenario | Exported brief | Clarification |
| --- | --- | --- |
| Data Analyst in Bangalore, India | [Markdown](samples/public/clear_request/market_brief.md) · [JSON](samples/public/clear_request/market_brief.json) | No clarification required |
| Engineer in Texas → Software Engineer | [Markdown](samples/public/ambiguous_request/market_brief.md) · [JSON](samples/public/ambiguous_request/market_brief.json) | [Question and answer](samples/public/ambiguous_request/clarification.json) |

- [Synthetic brief in Markdown](outputs/offline_demo/market_brief.md) and [JSON](outputs/offline_demo/market_brief.json) show a separate 12-posting Python Developer fixture. This historical example says **verification pending**. It is a format example, not a current publication audit.
- [Texas relevance audit](evaluations/texas_relevance_audit.md) compares 17 synthetic examples before and after the geography changes. These are fixtures, not a replay of rejected live ads.
- The separate live runs are private. The CLI destinations `samples/clear_request/` and `samples/ambiguous_request/` are Git-ignored pending redistribution review.

In the UI, choose **JSON** or **Markdown** on the verified brief. For a PDF, choose **Print → Save as PDF** in the browser. The API provides JSON and Markdown downloads. PDF layout and pagination depend on the browser.

## Architecture

```mermaid
flowchart LR
    User[Customer success manager] --> UI[React workspace]
    UI -->|Start, inspect, resume, cancel| API[FastAPI]
    API --> Manager[Run manager]
    Manager -->|Invoke or resume| Graph[LangGraph]
    Graph <-->|Thread checkpoints| Memory[(InMemorySaver)]
    Graph -->|Progress and warnings| Journal[Bounded event journal]
    Journal -->|Server-sent events| UI
    Graph -->|Structured drafts and tool choices| Model[LangChain provider]
    Model --> Groq[Groq]
    Model --> Gemini[Gemini]
    Graph -->|Validated tool arguments| Tool[search_jobs]
    Tool -->|HTTP requests| Adzuna[Adzuna]
    Adzuna -->|Job listings| Tool
    Tool -->|Normalized records| Graph
    Graph --> Analysis[Python analytics and evidence]
    Analysis --> Audit[Brief assembly and verification]
    Audit -->|Approved report or blocked status| API
    API -->|Evidence, audit and eligible exports| UI
```

One configured model provider handles a run. The model proposes tool calls through `bind_tools`. The [selection node](backend/app/agent/nodes/retrieval.py) reads `AIMessage.tool_calls` and checks tool name, call ID, approved title, location, country, page, age and remaining budgets. Only then does [search_jobs](backend/app/tools/jobs_search.py) execute. The next selection round receives compact summaries. The analysis stages retain the records.

| Layer | Technology and purpose |
| --- | --- |
| Workflow | LangGraph represents state transitions, interrupts, conditional routing and bounded batch dispatch. |
| Model boundary | LangChain supports Groq and Gemini through a common factory. Pydantic validates structured responses and domain records. |
| API and retrieval | FastAPI and Uvicorn expose run resources and event streams. HTTPX calls Adzuna with explicit timeouts and retry limits. |
| Analysis | Python computes counts, distributions, evidence IDs and policy grades so reviewers can trace the arithmetic independently of generated prose. |
| Client | React and TypeScript use Vite, React Router, TanStack Query and Recharts for run navigation, server state and charts. |
| Testing | pytest exercises the graph, providers, analytics and API. Playwright drives the browser against synthetic local services. |

### LangGraph execution

These three views follow the [compiled workflow](backend/app/agent/graph.py) used by FastAPI. Repeated boundary nodes connect the views. The API stops on retrieval failure and enables skill and report nodes. The CLI also supports diagnostic paths with different settings.

**1. Interpret and approve**

```mermaid
flowchart TD
    START([START]) --> begin --> intake
    intake -->|Clarification needed| prepare
    intake -->|Ready| finalize
    intake -->|Limit reached| unresolved
    intake -->|Failure| END([END])
    prepare --> clarify["clarify · interrupt"]
    clarify -->|Resume with answers| reassess
    reassess -->|Still ambiguous| prepare
    reassess -->|Limit reached| unresolved
    reassess -->|Ready| finalize
    reassess -->|Failure| END
    unresolved --> END
    finalize --> plan
    plan -->|Approval required| approve["approve · interrupt"]
    plan -->|Approval disabled| select
    plan -->|Invalid scope| END
    approve -->|Resume with approval or edits| select
    approve -->|Resume with cancellation| END
```

Both interrupts resume with `Command(resume=...)` on the same checkpoint thread. The default clarification limit is two rounds. The planner allows one correction before falling back to the confirmed title. Tool selection remains model-driven in either case.

**2. Retrieve and evaluate the cumulative sample**

```mermaid
flowchart TD
    select -->|Validated calls| execute
    select -->|Correct first invalid selection| select
    select -->|Stop or exhausted| finish
    execute -->|Next queued call| execute
    execute -->|Selection route available| select
    execute -->|Evaluate batch| finish
    finish -->|Retrieval failed| END([END])
    finish -->|Successful request| deduplicate
    deduplicate --> evaluate_relevance --> assess_quality --> assess_sufficiency
    assess_sufficiency -->|Below minimum and budget remains| adapt
    assess_sufficiency -->|Minimum met or cannot retry| finalize_evidence
    adapt -->|Unused approved title or page| select
    adapt -->|No eligible continuation| finalize_evidence
```

The shared retrieval router declares `select`, `execute` and `finish` as destinations. Once a search attempt exists and the queue is empty, it normally goes to `finish`. Further searches then go through `adapt`. A successful HTTP request can return zero usable postings. The minimum controls retry decisions and does not guarantee a sample of that size.

**3. Analyze, write and verify**

```mermaid
flowchart TD
    finalize_evidence --> analyze_demand --> normalize_salaries
    normalize_salaries --> analyze_compensation --> build_evidence
    build_evidence --> prepare_skills --> schedule_skills
    schedule_skills -->|Send batches within budget| extract_skills
    extract_skills -->|Merge results and schedule retries or splits| schedule_skills
    schedule_skills -->|No more dispatches| aggregate_skills
    aggregate_skills --> evaluate_confidence --> build_uncertainty
    build_uncertainty --> determine_outlook --> validate_confidence
    validate_confidence --> prepare_report
    prepare_report -->|Synthesis enabled and eligible| generate_brief
    prepare_report -->|Disabled or insufficient inputs| fallback
    generate_brief --> validate_brief
    validate_brief -->|Correctable error and budget remains| generate_brief
    validate_brief -->|Unavailable or exhausted| fallback
    validate_brief -->|Valid draft| finalize_brief
    fallback --> finalize_brief
    finalize_brief --> verify_brief
    verify_brief -->|First failure| correct_brief
    correct_brief --> verify_brief
    verify_brief -->|Second failure| verification_fallback
    verification_fallback --> verify_brief
    verify_brief -->|Eligible or recovery exhausted| finalize_verified_brief
    finalize_verified_brief --> END([END])
```

The [report nodes](backend/app/agent/nodes/report.py) and [verification nodes](backend/app/agent/nodes/verification.py) have separate recovery budgets. Only an eligible final result produces downloadable artifacts.

### API and observability

`POST /api/v1/runs` returns HTTP 202, a run URL and an opaque capability. The client pairs `Idempotency-Key` with `X-Client-Session` for retried starts and sends the capability as a bearer token on run-specific calls. The browser keeps session data in tab-scoped session storage.

| Relative to `/api/v1/runs/{run_id}` | Purpose |
| --- | --- |
| `GET` the run URL | Current status, progress and pending interrupt |
| `GET /interrupt`, `POST /resume`, `POST /cancel` | Review the pending question or plan, respond, or cancel |
| `GET /events` | Stream SSE events. Reconnect with `Last-Event-ID` and fetch a fresh snapshot after a reset. |
| `GET /evidence`, `GET /verification` | Inspect supporting records and verification outcomes |
| `GET /report`, `GET /export/json`, `GET /export/markdown` | Retrieve the eligible brief and downloads |

See the [API router](backend/app/api/router.py) and [stream client](frontend/src/services/stream.ts) for the wire contract.

## Reading the evidence

### Sample construction and skills

1. **Deduplication** resolves stable identifiers and vacancy links, then compares normalized content within employer and location groups. The default near-duplicate threshold is 0.90. The process selects a canonical posting without stitching fields from different ads.
2. **Relevance** uses a weighted average over applicable criteria. Default weights are title 40, location 25, seniority 15, skills 15 and work mode 5. Unrequested criteria do not inflate the denominator. The default acceptance and borderline thresholds are 70 and 50. Hard exclusions and missing evidence can override the score. US state matching uses normalized abbreviations and provider area metadata.
3. **Demand** counts unique relevant postings, identifiable employers, advertised titles and locations. The 7-, 14- and 30-day freshness windows overlap. They describe publication dates in the sample.
4. **Skills** are extracted in bounded batches from available descriptions. Names and quotes must match the submitted text. Normalized aliases count once per posting. Frequency divides supporting postings by successfully analyzed postings, including valid empty extractions. Coverage is shown against eligible descriptions and the full relevant sample. A 100% processing rate can coexist with sparse skill evidence.

### Compensation

The [normalizer](backend/app/analytics/salary_normalization.py) requires a valid positive range, known pay period and matching currency. Default annual multipliers are 12 for monthly, 52 for weekly, 260 for daily and 2,080 for hourly pay. Nonannual part-time or contract arrangements with insufficient schedule information are excluded. There is no foreign exchange conversion.

The [distribution](backend/app/analytics/compensation.py) uses one annual midpoint per usable employer disclosure and linear interpolation at `(n − 1) × quantile` for P25, median and P75. Provider estimates are separate. At eight or more usable disclosures the default policy checks 1.5 × IQR fences. It flags unusual values without trimming them. A salary recommendation also requires supported quartiles and consistent evidence.

**Live coverage caveat.** The current [Adzuna adapter](backend/app/services/normalization.py) reads salary bounds and the prediction flag. It does not establish currency, period or employer disclosure from those fields. A populated salary field can therefore yield no usable benchmark. The synthetic salary fixture exercises calculations that live results may leave unavailable.

### Confidence and hiring outlook

[Policy 9.1](backend/app/analytics/confidence_policy.py) uses configurable evidence-strength thresholds. These grades are engineering heuristics. They do not estimate statistical confidence intervals.

| Measure | Medium minimum | High minimum |
| --- | ---: | ---: |
| Supporting postings for a sample metric | 15 | 50 |
| Supporting postings for an individual skill | 5 | 15 |
| Coverage where applicable | 50% | 80% |
| Usable salary coverage | 20% | 50% |

Below the Medium threshold the grade is Low. Where support and coverage both apply, the weaker grade wins. Partial retrieval, unmet minima, unresolved relevance or other quality issues can cap confidence at Medium. Inconsistent evidence lowers confidence and removes unsupported references. A skill cannot outrank its extraction evidence.

**Candidate supply is unavailable.** The [outlook policy](backend/app/analytics/hiring_outlook.py) returns a provisional **Competitive** label with **Low** confidence. There is no matched applicant or qualified-candidate series. Listings alone cannot establish hiring difficulty, actual hires, market growth or time to fill.

### What verification establishes

The model drafts qualitative interpretations, recommendation reasons and a short summary caveat. Python inserts scope, sample size and the leading finding. A deterministic template remains available when synthesis is disabled, unavailable or invalid.

[Verification policy 11.1](backend/app/verification/engine.py) rebuilds analytics from retained observations and validated extraction results. It checks sample membership, salary normalization, numerical claims, skill rankings, source references, excerpts, recommendation eligibility and confidence. The verifier screens free prose for risky claims and flags interpretations requiring human review. It can rebuild once and then try a deterministic fallback, with verification after each attempt. Persistent critical failures block export. The [export guard](backend/app/services/report_export.py) checks the audit verdict and brief digest again.

Verification establishes consistency with the collected records. It cannot establish that a source is accurate, a link remains available, the sample represents the whole market or the model identified every relevant skill. A verified report may explicitly conclude that evidence is insufficient.

## Evaluation

### Offline checks

Local Windows results from 14 December 2026, using Python 3.13 and the working tree at test time. These suites overlap. Their counts measure software behavior on the tested cases.

| Check | Recorded result |
| --- | --- |
| Backend pytest | 392 passed in 136.20 seconds |
| Python dependency consistency | `pip check` found no broken requirements |
| ESLint | Passed with zero warnings |
| TypeScript and Vite production build | Passed |
| Playwright | 14 passed in 1.4 minutes |
| [Offline evaluation](evaluations/reports/evaluation_report.md) · [machine-readable results](evaluations/reports/evaluation_results.json) | 43/43 passed, zero blocked, skipped or critical failures, zero external connection attempts |
| Numerical and corruption checks within the evaluation | 56/56 numerical checks passed, 12/12 isolated corruptions detected, no false alarm on the single clean control |

ESLint checks JavaScript and TypeScript with recommended rules and zero warnings allowed. Generated API types and build/test artifacts are excluded. CI runs the same lint gate. Local checks used an isolated Vite output directory. The linked evaluation files are a separate saved run.

To reproduce from the repository root, stop local demo servers and free ports 8013, 8014 and 5183. Browser installation can require a download. The offline evaluation refreshes the files in `evaluations/reports/`.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest tests/ -v
.\.venv\Scripts\python.exe -m pip check
Pop-Location
.\backend\.venv\Scripts\python.exe evaluations\run_evaluation.py --offline
Push-Location frontend
npm.cmd run lint
npm.cmd run build
npx.cmd playwright install chromium
$env:BROWSER_CHANNEL = 'chromium'
npm.cmd test
Pop-Location
```

### Live checks

- **Recorded smoke test, 13 December 2026.** [E39 report](evaluations/reports/live_report.md) and [JSON](evaluations/reports/live_results.json) cover Gemini and Adzuna for Data Analyst in Bangalore. Three model calls led to one tool execution and one HTTP request. The smoke test checks tool selection and retrieval only. It does not measure extraction accuracy.
- **Local Groq and Adzuna checks.** The original Bangalore run used deterministic reporting. Later local exports for both scenarios recorded LLM-assisted synthesis. The underlying reports are private.

Live requests consume quota and may return different listings. The historical smoke harness checks Google credentials. Use the Groq diagnostics above for the Groq configuration.

## Operating limits

- **Large workloads.** Offline fixtures exercise 250-posting skill extraction and 300-posting analytics. Live completion at that scale depends on provider quotas, available listings and batch budgets and has not been established.
- **Search size.** The larger template profile targets 100 postings, requires 50 relevant postings, caps collection at 300 and permits two search retries. Its age window is 90 days. The smaller profile above is intended for limited quotas. A collection cap can be reached before enough postings qualify.
- **Model budget.** Groq pacing accounts for requests and tokens per minute and day. It estimates messages, tools or schema and reserves output tokens before dispatch, then reconciles reported usage. Calls share a process-local budget. Rate-limit responses trigger a cooldown and SDK retries are disabled. Other processes and applications can spend the same account quota. Check account limits before increasing concurrency or batch sizes. A conservative byte estimate can reject a batch if tokenizer data is unavailable.
- **Persistence.** The API run manager and LangGraph `InMemorySaver` keep state in one server process. Use a single worker. Restarting the server loses pending approvals, checkpoints and event history. Defaults allow two active runs and 20 retained runs, with a 60-minute retention window for inactive runs. Download eligible reports before cleanup or restart.

## Repository structure

```text
.github/workflows/ci.yml       Automated checks
backend/
  app/
    agent/                     LangGraph nodes, routing and prompts
    analytics/                 Demand, pay and skill calculations
    api/                       HTTP routes and streaming
    observability/             Execution telemetry
    providers/                 Model and job data integrations
    schemas/                   Typed contracts
    services/                  Research orchestration and reporting
    tools/                     Model-callable tools
    verification/              Evidence checks
  scripts/                     Diagnostics, CLI and offline UI server
  tests/                       Backend regression tests
frontend/
  src/                         React pages and components
  tests/                       Playwright scenarios
docs/screenshots/              Desktop and mobile UI captures
evaluations/                   Evaluation runner, cases and reports
outputs/offline_demo/          Historical synthetic brief
samples/                       Scenario export directories and confidence inspector
```

## Screenshots

These captures show the application with synthetic data. They illustrate the review workflow and may differ from the latest build.

![TalentScout research workspace with a hiring request](docs/screenshots/workspace-1440.png)

| Screen | Desktop | Mobile |
| --- | --- | --- |
| Research workspace | [1440 px](docs/screenshots/workspace-1440.png) | [390 px](docs/screenshots/workspace-390.png) |
| Clarification | [1440 px](docs/screenshots/clarification-1440.png) | [390 px](docs/screenshots/clarification-390.png) |
| Plan approval | [1440 px](docs/screenshots/plan-1440.png) | [390 px](docs/screenshots/plan-390.png) |
| Execution activity | [1440 px](docs/screenshots/activity-1440.png) | [390 px](docs/screenshots/activity-390.png) |
| Market brief | [1440 px](docs/screenshots/brief-1440.png) | [390 px](docs/screenshots/brief-390.png) |
| Supporting evidence | [1440 px](docs/screenshots/evidence-1440.png) | [390 px](docs/screenshots/evidence-390.png) |
| Verification audit | [1440 px](docs/screenshots/audit-1440.png) | [390 px](docs/screenshots/audit-390.png) |

## Future improvements

- Persist checkpoints and event history with authenticated run ownership.
- Coordinate quotas across workers and track account usage outside the application.
- Evaluate relevance on a labelled set of geographic and job-title edge cases.
- Add sources with explicit pay periods, currencies and disclosure provenance. Evaluate candidate supply separately using an appropriate, permissioned dataset.
