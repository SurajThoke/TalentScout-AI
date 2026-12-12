# Phase 10 market briefs

The interactive CLI enables the report extension of the existing graph. Service
callers opt in with `Settings(reports_enabled=True)` or `REPORTS_ENABLED=true`.
Earlier callers can still stop at the confidence summary. The diagram and
replacement channels are in [state design](state_design.md).

## Offline walkthrough

Run in PowerShell from the repository root with the backend environment installed.

~~~powershell
Set-Location backend
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\test_agent.py --report-demo
$brief = Get-ChildItem reports\synthetic\*.json | Sort-Object LastWriteTime -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe -c "from app.schemas import MarketBrief; import pathlib,sys; b=MarketBrief.model_validate_json(pathlib.Path(sys.argv[1]).read_bytes()); print(b.summary, b.generation)" $brief.FullName
~~~

The demo mocks intake, planning, tool selection, job retrieval and skill batches.
Only the fixture supplies explicit INR annual employer disclosures. Real records
without source, period or currency continue through the existing exclusions.
Synthetic files carry a warning in the original request and Markdown. Keep them
separate from real assessment samples.

For interactive research with configured providers, run
`python scripts/test_agent.py --skills --export-dir reports/real "Python Developer in Bangalore"`
with the backend virtual environment active. Approve or edit the plan when prompted.
Add `--deterministic` to skip synthesis. Only the offline demo avoids all live
provider calls. Smoke modes also disable synthesis to preserve quota.

## Inputs and synthesis

The context contains validated scope, request fields, top five employers and
titles, salary methodology and distribution, top ten skills plus priorities,
quality counts, selected Phase 9 confidence and evidence, assumptions, outlook
and all structured limitation descriptions. No raw posting bodies, clients,
provider responses or execution logs enter the prompt. The builder measures
compact UTF-8 JSON bytes. Above `REPORT_CONTEXT_BYTES` (48000 by default) it
uses local assembly without dropping limitations. This is a byte budget, not a
token estimate.

The dedicated prompt treats all context fields as untrusted. Gemini returns
`BriefDraft` through the existing structured provider. Its summary uses
`{scope}`, `{volume}` and `{finding}`. Three short interpretations identify a
metric and cite its evidence. Python constrains the recommended references
and lets the model explain them and add caveats. Checks cover sentence count,
section membership, references, choices, numeric prose and common unsupported
claims. Only validated text enters the checkpoint. Python supplies the numbers,
sample counts, classification, evidence ledger and execution history.

`REPORT_LLM=false` forces local generation. `REPORT_CALL_BUDGET` accepts 0, 1
or 2 (default 2). The SDK receives one attempt per invocation. A malformed
response permits one fresh structured call with compact validation feedback
when budget remains. Authentication, quota, timeout and provider availability
failures go directly to fallback. The local templates also cover an empty
sample, unavailable pay, incomplete extraction and exhausted budgets.
Measured usage is recorded per invocation. Unknown token counts stay null.

## Decision rules

- Preserve the requested title. An exact normalized match supplies observed
  spelling and frequency. Without a match, mark the request unvalidated.
  Other title variants remain visible for discussion.
- Use employer-disclosed annual P25 and P75 as an indicative starting range
  only with consistent evidence and at least `salary_iqr_min_sample` usable
  observations (default eight). Smaller samples retain descriptive statistics.
  Provider estimates stay separate. [Salary methodology](analytics_methodology.md)
  covers conversions and exclusions.
- Rank supported canonical skills by requested match, explicit requirement
  count and observed frequency. Show up to three priorities. Required and
  preferred counts remain separate. The denominator for analysed frequency
  excludes failed extractions. Dataset frequency uses all relevant postings.
- Use the [Phase 9 outlook](confidence_and_hiring_outlook.md) unchanged.
  A provisional Competitive label cannot establish actual hiring difficulty.

## Artifacts and review

Version 1.0 JSON includes report ID, request, summary, demand, compensation,
skills, insights, recommendations, hiring_outlook, confidence, evidence,
run_notes, limitations and generation. Timestamps use ISO format and missing
statistics stay null. Supporting counts use distinct cited posting IDs.
Each record maps an evidence ID to its metric, units, supporting IDs, method
and available public references. Run notes include the final plan, review,
clarifications, attempts, quality, retries, stopping reason and warnings.
Generation records the method, reason and budget use. Verification is pending
until the [Phase 11 audit](evidence_verification.md) approves publication.

Markdown renders scope, executive summary, hiring demand, compensation, skills,
recommendations, outlook, evidence and confidence, research notes, then
assumptions and limitations. E-numbers refer to the ordered JSON ledger.
Numbers are rounded for display to at most two decimals. N/A means unavailable.
The exporter escapes untrusted text and formats only validated public links.
Filenames use a fixed prefix and sanitized run ID. Exports can contain user
answers and short evidence excerpts. Review before sharing.

Structural checks cannot establish the truth of every sentence. Final exports
include the audit and its limitations. The in-memory checkpoint stores both
representations, so large ledgers increase memory use. Offline mocks do not
establish live Gemini compatibility. Phase 8 live verification remains pending
due to quota availability.
