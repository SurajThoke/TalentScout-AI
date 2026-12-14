# TalentScout AI public assessment demo

Use the existing GitHub repository and main branch. This guide prepares a personal,
non-commercial demonstration under [Vercel Hobby terms](https://vercel.com/docs/limits/fair-use-guidelines).
Confirm eligibility and available free usage before connecting either service. Do not
enable paid plans, overages, databases, disks, or keep-alive jobs. Creating either
project can immediately deploy the selected commit. Wait until changes have been
reviewed and intentionally pushed to main.

## Render

1. In Render select New → Blueprint, connect the existing repository, choose main
   and the root `render.yaml`. Confirm one Free Python web service. Alternatively
   create one Web Service manually using the identical values below. Do not create both.
2. Supply ALLOWED_ORIGINS as a JSON array of exact origins, for example
   `["https://your-project.vercel.app"]`. If the production URL is unknown,
   use `["http://localhost:5173"]` temporarily and replace it after Vercel assigns
   the domain. No path, wildcard, trailing slash or preview-domain pattern.
3. Review and apply only when ready to deploy. Copy the assigned HTTPS origin.
   Check `GET /api/health` for HTTP 200 and `{"status":"ok"}`. This is liveness
   only. It does not contact providers or test report generation.

| Setting | Value |
| --- | --- |
| Name / runtime / plan | talentscout-ai-demo / Python / Free |
| Branch / root directory | main / backend |
| Automatic service deploys | Off |
| Build | `python -m pip install -r requirements.txt && python -m pip check` |
| Start | `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --limit-concurrency 32 --no-access-log` |
| Health check | /api/health |

The Blueprint supplies all the following except ALLOWED_ORIGINS. In the manual
setup enter each variable separately. Render supplies PORT and RENDER automatically.

```dotenv
PYTHON_VERSION=3.13.12
PUBLIC_DEMO=true
ALLOWED_ORIGINS=["https://your-project.vercel.app"]
MAX_ACTIVE_RUNS=1
MAX_RETAINED_RUNS=5
RETENTION_MINUTES=10
STARTS_PER_HOUR=30
MAX_RUN_EVENTS=250
PROVIDER_CONCURRENCY=1
SKILL_MAX_CONCURRENCY=1
```

[Render sets RENDER](https://render.com/docs/environment-variables) so the standard
entry point forces demo mode there even if PUBLIC_DEMO is unset or false.
Leave all provider keys and LangSmith tracing variables unset. Do not mount local
reports or private samples. The server replaces initial inputs with a synthetic
request and uses local model responses, six fictional postings and template reports.
The graph still performs clarification, approval, extraction and verification.
Use sample answers only. The UI sends form values and the server processes replies.

## Vercel

1. On the personal Hobby account select Add New → Project and import the same
   repository. Set production branch main, root directory frontend, framework Vite,
   [Node.js 22.x](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions),
   install command `npm ci`, build command `npm run build`, output `dist`.
   Static hosting needs no start command.
2. Add both public build variables to Production before building. Replace the example
   with the actual Render HTTPS origin, without /api or a trailing slash.
   `VITE_API_BASE_URL=https://your-service.onrender.com` and
   `VITE_PUBLIC_DEMO=true`. Missing values default to local development and a live
   label. Rebuild after changing either. Never put secrets in VITE variables.
3. Deploy when approved. Set Render ALLOWED_ORIGINS to the exact assigned Vercel
   production origin and restart the service if needed. Preview domains need separate
   explicit authorization. Local development with ALLOWED_ORIGINS unset allows
   localhost and 127.0.0.1 on port 5173.
4. [Vite SPA rewrites](https://vercel.com/docs/frameworks/frontend/vite) in
   frontend/vercel.json handle BrowserRouter refreshes. All API traffic goes directly
   to Render over HTTPS. Keep bearer capabilities in request headers and out of URLs.

## Hosted acceptance checks

- Wait for health after a cold start. Retry the connection check if the UI's
  five-second timeout expires. Confirm the Synthetic demo banner.
- Enter “Hire a Python Developer”, answer “Bangalore”, refresh in the same tab
  at plan approval and approve. Check the browser network panel for successful
  OPTIONS, POST and authenticated GET requests. Confirm incremental text/event-stream
  frames and reconnect with Last-Event-ID. A completed run should replay to terminal.
- Review the verification audit and download JSON and Markdown. Check synthetic
  markers, attachment filenames and the absence of private data. Confirm a request
  without the run capability returns 401. Check memory in Render metrics with five runs.
- A failed preflight usually means an incorrect origin. A 429 can mean an active
  run, five retained runs or the hourly start cap. A saturated server can return 503.

## Constraints and private live use

[Render Free](https://render.com/docs/free) sleeps after 15 idle minutes and shares
750 free instance hours per workspace per month. Cold starts can take about a minute.
Build and bandwidth quotas also apply. The 512 MB service uses one worker because
checkpoints, capabilities, SSE history and rate counters are in memory. Restarts,
sleep or redeployment can lose runs. Idle runs expire after ten minutes plus cleanup
delay. Download completed reports promptly. No durable storage or cross-worker resume.

POST bodies are capped at 64 KiB, request text at 4,000 characters by default and
connections/tasks limited by Uvicorn. Limits are process-wide. Anyone can start
a demo and exhaust shared slots. CORS cannot authenticate callers. There is no
per-user fairness or durable abuse protection. Protect run capabilities as secrets.

For live research use a separate trusted local environment, unset RENDER and
PUBLIC_DEMO, configure backend/.env per backend/.env.example and run from backend
with `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1`.
Use ADZUNA_APP_ID, ADZUNA_APP_KEY and either LLM_PROVIDER=gemini with GOOGLE_API_KEY
and GEMINI_MODEL or LLM_PROVIDER=groq with GROQ_API_KEY and GROQ_MODEL. Use the
local frontend with VITE_PUBLIC_DEMO=false and VITE_API_BASE_URL=http://127.0.0.1:8000.
Never publish that listener. Start requests lack user authentication. Require an
authenticated gateway, user limits and provider-side quota controls before remote
live use. Search and skill budgets and process-local Groq throttling do not enforce
an account-wide spending ceiling. Live workloads were not sized for this plan.

## Local verification

From backend run `python -m pip check` and `python -m pytest -q` on Python 3.13.
From frontend run `npm ci`, `npm run lint` and `npm run build` on Node 22.
The public demo test simulates HTTPS origins in process. Linux wheel resolution
and a Windows five-run peak working set of about 200 MiB are preliminary checks.
Actual Linux RSS, TLS, proxy streaming and cloud availability require hosted tests.
