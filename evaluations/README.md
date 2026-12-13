# Reproduce Phase 14

Use Python 3.13 and Node 22. From the repository root in PowerShell, create the environment if needed.

```powershell
python -m venv backend/.venv
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
backend\.venv\Scripts\python.exe -m pip check
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location
Push-Location frontend
npm.cmd ci
npm.cmd run lint --if-present
npm.cmd run build
$env:PLAYWRIGHT_JSON_OUTPUT_NAME = "test-results/browser.json"
npm.cmd test -- --reporter=list,json
npm.cmd audit
Pop-Location
backend\.venv\Scripts\python.exe evaluations/run_evaluation.py --offline --browser frontend/test-results/browser.json
```

Playwright starts scripts.offline_ui on 8013, its assembly failure variant on 8014 and Vite on 5183. Leave those ports free. Windows defaults to installed Chrome. For bundled Chromium, run `npx playwright install chromium` in frontend and set `$env:BROWSER_CHANNEL = "chromium"` before testing. The build includes tsc --noEmit. No lint script is configured. Package installation and dependency audits require registry access.

With the backend environment active, these commands work from the root on either platform.

```sh
python evaluations/run_evaluation.py --offline
python evaluations/run_evaluation.py --offline --category compensation
python evaluations/run_evaluation.py --offline --case E19
python evaluations/run_evaluation.py --offline --case E20
python evaluations/run_evaluation.py --offline --case E43
python evaluations/run_evaluation.py --offline --case E44
```

Full results go to [Markdown](reports/evaluation_report.md) and [JSON](reports/evaluation_results.json). Filtered runs use filtered_* and live runs use live_*. Browser statistics are imported only with --browser. Supply a freshly generated Playwright JSON file. The browser command has its own exit code. Failed required scenarios and blocked required smoke tests exit nonzero. An empty selection is an error.

## Optional live check

Only when quota is available, configure GOOGLE_API_KEY, GEMINI_MODEL, ADZUNA_APP_ID and ADZUNA_APP_KEY in backend/.env and run `python evaluations/run_evaluation.py --live-smoke`. E39 auto-approves a Data Analyst search in Bangalore. It can consume quota for interpretation, planning, up to two selection rounds and one skill call, with at most one Adzuna request for five jobs. Brief generation is deterministic. E39 scores tool selection and retrieval only. Check analysed_count separately. Missing configuration and recognized quota errors block the check. There is no synthetic substitution. See the [live verification notes](../docs/evaluation_methodology.md#live-verification).

## Extending the suite

Add a stable Case in cases.py and return named observations from the relevant evaluator. Expectations live in the catalog. Never compute expected values with the service under test. Keep payloads, secrets, raw URLs, capability tokens and model text out of results. Use the existing application fixtures and check actual graph checkpoints, service outputs or API responses. The runner dispatches scenarios separately from pytest. Recorded mode is reserved in the schema and currently has no fixtures or CLI selection.

See [methodology](../docs/evaluation_methodology.md) and [traceability](../docs/assessment_traceability.md).
