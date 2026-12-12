# Adaptive search and evidence quality

Phase 6 stops at a validated EvidenceDataset. A sample can be useful while
remaining incomplete. A minimum count says nothing about market representativeness,
salary disclosure or coverage of an individual employer.

## Execution

```mermaid
flowchart LR
    Plan -->|optional| Approve
    Approve -->|cancel| End
    Approve -->|approve| Select
    Plan -->|auto| Select
    Select -->|one initial correction| Select
    Select -->|valid| Execute
    Execute -->|queued within limits| Execute
    Execute --> Finish
    Select -->|stop| Finish
    Finish --> Deduplicate --> EvaluateRelevance --> AssessQuality --> AssessSufficiency
    AssessSufficiency -->|short with budget| Adapt
    Adapt -->|unused approved pages| Select
    Adapt -->|none| FinalizeEvidence
    AssessSufficiency -->|sufficient or stopped| FinalizeEvidence
    FinalizeEvidence --> End
```

[State ownership](state_design.md) covers intake and same-thread interrupts.
Each attempt comprises one Gemini tool-call batch, with one possible initial
format correction. Gemini chooses search_jobs calls through bind_tools.
Only compact page summaries, approved parameters, remaining budgets and aggregate
gaps go back to Gemini. Descriptions are untrusted. There is no LLM relevance pass.

Attempt zero permits up to INITIAL_TOOL_CALLS (8). MAX_SEARCH_RETRIES permits
0–2 more batches. MAX_TOOL_CALLS (16), MAX_HTTP_REQUESTS (24 Adzuna attempts,
including transport retries), MAX_SELECTION_ROUNDS (4 Gemini selection turns)
and MAX_POSTINGS_PER_RUN (300 distinct internal IDs before content matching)
span the run. Intake and planning calls are separately measured in provider_usage.
The initial cap shrinks to fit global limits. A tool closure limits HTTP retries
to remaining capacity. A partial final page can produce over_capacity rows.
These settings are engineering ceilings, independent of account quotas.

The approved minimum defaults to 50 and target to 100. The effective target
fits the run cap. A reviewer may tighten MAX_AGE_DAYS (90 in the example,
30 when unset for existing deployments). Age is checked again at retrieval time.
Provider totals only help close pages. Reaching the relevant minimum can stop
queued calls before the target. When short, duplicates or exclusions favor
unused approved titles. Otherwise the model may select unused titles or the
next consecutive pages. The graph rejects replay, skipped pages, altered scope
and exhausted titles. Age, location, specialty, skills, level and mode remain
fixed. A materially different search needs a fresh reviewed plan.

Cancellation, provider failure after bounded transport retries, no valid calls,
no permitted pages or exhausted budgets terminate retrieval. Earlier successes
survive failure. An empty sample carries no_evidence and reasons. Each attempt
records actual calls and elapsed time through quality evaluation. A better
copy of an existing vacancy does not count as newly discovered. The final
snapshot recomputes all decisions, so attempt gains can differ from net change.

## Identity and traceability

1. Link equal internal IDs, provider-scoped IDs and reliable matching vacancy
   URLs, including transitive links. Normalize hosts locally without fetching
   links. Preserve recognized identifiers such as id, job_id and gh_jid.
   Remove tracking parameters. Discard unknown query keys or fragments and
   disable URL matching when this loses possible identity information.
2. Block remaining comparisons by normalized nonempty employer and location
   plus country. Require compatible employment, work mode, seniority and
   publication times within 48 hours when both dates exist. Identical normalized
   titles and descriptions of at least eight words count as exact fingerprints.
3. Near matches require the same title tokens, at least 15 shared description
   tokens, matching number sequences and no conflicting salary records.
   Token Jaccard similarity is intersection size divided by union size.
   NEAR_DUPLICATE_THRESHOLD defaults to 0.90.
4. Rank whole observations by source availability, description length,
   employer, location, timestamp and salary completeness and attribution.
   Stable IDs, serialized records and call numbers break ties. Never combine
   salary fields. Conflicts appear in duplicate explanations. Every retained
   ID maps to a one-based source call in the zero-based attempt history.
   Full observations and excluded canonical records stay in checkpoint state.

Generic permalinks, repeated employer templates and missing provider IDs can
collapse distinct vacancies. Changed text, missing employers, location spelling
and repost dates can leave duplicates. Salary differences alone cannot resolve
identity. Removed URL parameters can make a link unusable.

## Relevance

For each applicable criterion multiply its 0–100 score by its weight, sum,
then divide by the sum of applicable weights. Unknown values contribute 50
and are flagged. Unspecified preferences contribute no weight. These are
heuristic scores without probability calibration.

| Criterion | Weight | Evidence |
| --- | ---: | --- |
| Title | 40 | Exact or approved alternate gets 100. Otherwise use requested core token recall, with an 85 floor for aligned family and shared specialty. |
| Location | 25 | Country and requested locality tokens, including Bangalore/Bengaluru and NYC aliases |
| Seniority | 15 | Explicit level or title indicators, with entry and junior compatible |
| Skills | 15 | Fraction of mandatory skill groups present in title or description, including normalized aliases |
| Work mode | 5 | Explicit mode or text indicators for remote, hybrid and onsite |

Confirmed wrong country, conflicting discipline or specialty, incompatible
level or mode and excessive age override the score. Below 50 is irrelevant.
Missing required skill evidence without a description, no title overlap or
multiple unknown criteria can yield insufficient_information. Scores below
70, title scores below 60, locality discrepancies, unverified required skills
or an unconfirmed requested work mode require borderline review. Only relevant records enter
dataset.postings. A single unknown can still require review on a retained row.
The two overall thresholds and weights are configurable.

Text matching can misread negation, acronyms, geographic qualifiers and
aspirational skill mentions. Country is ordinarily the queried provider market.
The intake model can miss requirements. Review the plan before collection.
The fallback technical vocabulary cannot interpret arbitrary prose or industry
requirements. Missing dates prevent independent freshness verification.

## Count and percentage contracts

Raw received = rejected raw + normalized. Normalized = over capacity +
total collected. Total collected counts admitted observations, including
repeats, and equals unique + exact duplicates + near duplicates. Unique is
the sum of relevant, borderline, irrelevant and insufficient information.
Every percentage is 100 times the following ratio rounded to two decimals.
A zero denominator returns null.

| Metric | Numerator | Denominator |
| --- | --- | --- |
| Duplicate rate | Exact plus near removals | Total collected |
| Acceptance rate | Relevant | Unique |
| Description coverage | Present descriptions | Relevant |
| Source URL coverage | Present links | Relevant |
| Employer coverage | Named employers | Relevant |
| Date coverage | Present publication timestamps | Relevant |
| Salary availability | At least one numeric amount without malformed or reversed range | Relevant |

Available salaries partition into employer-disclosed, provider-estimated and
unknown source. A negative prediction flag alone cannot establish disclosure.
Freshness windows are cumulative against each record's retrieval time.
Skill extraction coverage stays null. No demand or compensation analysis runs.

