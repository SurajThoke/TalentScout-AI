# Phase 11 evidence verification

Pydantic validation enforces shape and local constraints. It cannot establish
factual accuracy. Policy 11.1 checks consistency with the collected records.
Those records may be incomplete, selectively disclosed, stale or inaccurate.

## Publication workflow

~~~mermaid
flowchart LR
    Draft[Phase 10 candidate] --> Audit[Verify brief]
    Audit -->|eligible| Finalize[Attach result and export]
    Audit -->|first failure| Repair[Rebuild from records]
    Repair --> Audit
    Audit -->|second failure| Fallback[Remove model prose]
    Fallback --> Audit
    Audit -->|third failure| Block[Keep diagnostics only]
~~~

The graph runs on the existing thread after generation when reports are enabled.
It never calls a model or visits a source during verification. The verification
budget is independent of Phase 10. Repair retains safe draft wording where
possible. A failed narrative screen removes model prose. The last fallback
always uses application templates. Each candidate receives a full fresh audit.
No node resets synthesis calls, usage or correction counters.

The first result is retained separately in initial_verification. Each history
entry records the strategy, affected IDs and IDs cleared by the next audit.
A critical issue prevents publication regardless of the other results. A
blocked run keeps research records, the initial audit and terminal diagnostics,
with no final_brief and an empty report_exports mapping. See
[state ownership](state_design.md) for the checkpoint channels.

## What is checked

* The engine reads structured fields directly. Stable section paths, rank
  positions and canonical metric names identify scalar claims, distributions,
  insights, recommendation rows and ledger records. Related fields such as a
  ranked skill's aliases, percentages and classifications form one comparison.
  The check table contains reported and expected values. A successful ledger
  comparison stores its scalar value and links to the full evidence record.
* The canonical rebuild repeats deduplication, reconciles the retained sample
  with relevance decisions and checks search attempts against the dataset.
  Demand uses the original UTC reference and search windows. Employer and title
  rankings use descending counts followed by canonical names. Provider totals
  cannot substitute for unique postings. The quality report uses actual
  attempts, observations, exclusions, duplicates and missing fields.
* Compensation starts with individual posting salaries. The
  [analytics methodology](analytics_methodology.md) filters invalid ranges,
  incompatible currencies and unknown periods and separates estimates.
  Annual midpoint quartiles interpolate at zero-based index (n − 1) × p.
  Missing measurements remain null. Structured values normally match exactly.
  Scalar percentages, coverage, median and quartiles may also match the
  reference rounded to two decimals. Counts and IDs have no tolerance.
* Submitted descriptions must match the canonical batch planner. Validated
  posting results are rechecked, aliases normalized and support counted by
  unique posting. Required takes precedence over preferred and unspecified.
  Skill prevalence uses successful analyses. Extraction and dataset coverage
  use eligible and all relevant postings respectively. A failed analysis
  cannot establish absence. Replayed identical batches count once.
* Recomputed evidence records must match the candidate ledger including order,
  IDs, metric, units, method, denominator, unique support, source URL, provider
  and quotes. The verifier checks excerpts against submitted and original text.
  It distinguishes literal matches from NFC and whitespace-normalized matches.
  Upstream extraction also requires a contiguous whitespace-normalized quote.
  Text presence does not validate semantic interpretation. A matching source
  reference establishes neither authenticity nor current link availability.
* Phase 9 recomputes sample sizes, coverage, caps, downgrades and the single
  outlook. A provisional Competitive label cannot establish candidate supply
  or hiring difficulty. Research notes use the actual request, clarifications,
  approval, retry history, warnings and attempts. Generation usage is checked
  against the provider ledger.
* Application templates are shared for presentation. The audit projects them
  over freshly rebuilt analytics and independently checks recommendation
  invariants. Title matching preserves requested wording and seniority unless
  an exact normalized observation is available. An unmatched default is
  unvalidated. Salary requires the configured minimum of usable disclosures,
  the same annual currency, sample and P25–P75 range. Estimates cannot qualify.
  Explicit requested skills restrict priorities after alias normalization.
  Without an explicit list, a skill needs support from at least two relevant
  postings to become a discussion priority. Single mentions remain in analysis.
  Priority confidence cannot exceed the weakest contributing assessment.
  Job relevance and mention counts alone cannot prove hiring suitability.

## Interpretation and export

Critical issues include mismatched figures, unsupported references, changed
outlook, unsafe configuration exposure and high-risk model assertions. The
risk screen checks free wording for unsupported numbers, predictions, scarcity,
comparisons, causal claims and mandatory requirements. It recognizes selected
negations and uncertainty statements. It can miss paraphrases or flag harmless
wording. It cannot guarantee comprehensive semantic correctness. Qualitative
interpretations receive warnings. Absent measurements are informational.

The JSON verification object includes policy, checks, issues, corrections,
eligibility and cumulative audit seconds excluding repair and rendering.
Each unique claim has one outcome. Inspected equals passed plus failed plus
not automatically verifiable plus not applicable. Counts describe consistency
checks. A pass rate would not be factual accuracy or a calibrated probability.

Only approved reports carry the final verification marker. The exporter
checks a SHA-256 digest of the audited payload before rendering JSON and
Markdown. This detects stale content in the application. It is not a digital
signature. Neither external JSON nor a changed checkpoint is a trusted source
of publication authority. Both representations can include user answers and
excerpts. Review them before sharing. Large ledgers increase checkpoint memory.

## Reproduce offline

From backend in PowerShell run

~~~powershell
.\.venv\Scripts\python.exe scripts\test_agent.py --verification-demo
.\.venv\Scripts\python.exe scripts\test_agent.py --adversarial-demo
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
~~~

A synthetic 12-posting run changed posting volume, salary median, summary,
a priority skill and an evidence ID. Seven claims failed, including the
ledger order and priority support checks. Publication was withheld. One
rebuild produced 255 passing claims, zero failures, one unverified
interpretation and five unavailable values out of 261 inspected. The test
suite also forces repeated bad output through the fallback to confirm blocking.
Timings vary per run. These offline results do not confirm live Gemini skill
extraction, which remains pending due to quota availability.
