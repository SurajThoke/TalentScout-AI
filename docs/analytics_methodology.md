# Phase 7 analytics methodology

## Scope and reproducibility

The graph runs four sequential local nodes after finalize_evidence. Each consumes
validated checkpoint data. No node calls an LLM, a provider or an exchange-rate
service. The [state diagram](state_design.md) shows the integration.

```mermaid
flowchart LR
    FinalizeEvidence --> AnalyzeDemand --> NormalizeSalaries
    NormalizeSalaries --> AnalyzeCompensation --> BuildEvidence
    BuildEvidence --> AnalyticsReady
```

Only dataset.postings is eligible. These are the canonical, relevant Phase 6
records. Services reject repeated internal IDs and sort by ID. Raw observations,
borderline or excluded rows, duplicate copies and provider totals never enter
the sample. Original records remain available unchanged. The analysis reference
is the timezone-aware evidence finalization event time, persisted once per run.
Executed age windows in days come from the actual call parameters.

The run status remains compatible with Phase 6. analytics_status is analytics_ready
even when there is no usable salary, since zero coverage is a result. A failed
salary calculation yields partial with demand and its evidence preserved.
Warnings avoid raw exceptions. Provider usage remains unchanged.

## Demand

Every count describes collected advertisements. Job advertisements and actual
hires differ. The sample does not represent the entire labor market or measure
candidate supply. A publication snapshot cannot establish a growth trend.

* The denominator for group shares is all relevant unique postings, including
  those with missing employers. Every ranked group retains the exact supporting
  IDs. Unknown employer labels and missing names contribute to missing_employer_count.
* Employer keys fold case, collapse whitespace, normalize punctuation and expand
  Ltd, Pvt Ltd and Inc to equivalent forms. Suffixes remain part of identity.
  There is no fuzzy matching or agency-to-client mapping. Punctuation can still
  conflate brands and variations can split one employer. Display the most common
  observed spelling, resolving ties lexically. Sort groups by descending count,
  then canonical key.
* Titles fold case and whitespace only. Keep original aliases and distinguish
  primary, approved alternative and other observed titles. No seniority stripping
  or invented title recommendations.
* Location, employment type, mode and seniority distributions use recorded fields
  with an explicit unknown bucket. No inference from the request. The Adzuna
  adapter may lack structured seniority or mode.
* Convert publication times to UTC. Count elapsed 24-hour days relative to the
  common reference. Cumulative windows include exactly 7, 14 and 30 days.
  Exclusive chart buckets are [0,7], (7,14], (14,21], (21,30], over 30 and
  unknown. Invalid provider dates become missing in normalization. Missing and
  future dates contribute only to unknown. Date counts use UTC calendar dates.
  Retrieval timestamps never replace missing publication times.

## Salary provenance and exclusions

[Adzuna search](https://developer.adzuna.com/docs/search) shows salary bounds and
salary_is_predicted. [Jobsworth](https://developer.adzuna.com/docs/jobsworth)
describes the provider's prediction service. The adapter treats a positive
prediction flag as estimated. A false flag or numeric bounds alone cannot
establish employer disclosure. Only explicitly attributed employer records
qualify for the primary sample. Positive prediction metadata takes precedence.
Unknown attribution stays separate. The public example does not establish
per-record currency or period across markets. The current adapter leaves these
unknown. Real searches can therefore return no usable salary statistics.

Phase 7 counts any salary information when a bound, malformed salary value or
salary excerpt is present. A prediction flag alone is insufficient. Phase 6
quality instead counts non-malformed numeric amounts without reversed ranges.
The four disjoint source buckets are employer-disclosed, provider-estimated,
unknown and missing. Original SalaryRecord values and validation diagnostics
remain attached to each normalization result.

| Coverage expressed as percent | Numerator |
| --- | --- |
| Availability | Any salary information |
| Employer disclosure | Explicit employer attribution, including unusable records |
| Usable disclosed | Compatible annual disclosed midpoints |
| Estimated | Provider estimates, including unusable records |

Each divides by all relevant postings and multiplies by 100. Empty denominators
yield null. A usable estimate contributes only to estimates, never to primary
statistics. Salary disclosure may be selective. Estimates are not employer offers.

## Annual equivalents

Require positive finite two-sided bounds. Equal bounds represent fixed pay.
One-sided, reversed, malformed, missing and zero ranges are excluded without
swapping or imputing bounds. Missing pay periods, missing currencies and
currencies different from the plan's preferred currency are excluded. There
is no conversion between currencies. A country-derived preference selects
the requested unit only. It never supplies a posting's missing currency.

| Period | Annual multiplier | Setting |
| --- | ---: | --- |
| Annual | 1 | unchanged |
| Monthly | 12 | MONTHS_PER_YEAR |
| Weekly | 52 | WEEKS_PER_YEAR |
| Daily | 260 | DAYS_PER_YEAR |
| Hourly | 2080 | HOURS_PER_YEAR |

Preserve applied factors on each converted record. Nonannual conversion assumes
a regular full-year schedule. Skip it for identifiable part-time, contract,
temporary, fixed-term, freelance or casual arrangements. Unknown schedules can
still bias estimates. Exclusion reasons use the first blocking issue. The
normalized_salaries list includes all records. Compensation excluded_records
also explains why compatible estimates and unknown origins are outside the
primary sample. Salary issues never remove a posting from demand.

## Statistics and charts

One representative observation per posting is the arithmetic midpoint of its
annual bounds. Sort the complete sample once. For p in 0.25, 0.50 and 0.75,
interpolate linearly between adjacent observations at zero-based rank
(n - 1) × p. Compute extrema from midpoints. The middle half spans P25 to P75.
A singleton gives identical extrema and quartiles. An empty distribution has
null statistics, period and currency. The CLI renders N/A. Only presentation
rounds values. Small samples can produce unstable statistics.

Chart consumers can use demand freshness_buckets, employers, titles and
distributions directly. Compensation supplies the five-number summary,
middle_50, source_distribution, exclusion_counts and histogram. The latter
uses up to ten equal-width annual bins, lower inclusive and upper exclusive
except the last includes the maximum. Constant values share a single bin.
Histogram counts reconcile with the primary sample. No sample gives no bins.
All frequency chart heights count postings. Source counts cover all relevant
postings and exclusions cover only postings outside the primary distribution.

Flag high-to-low ratios at least SALARY_RANGE_RATIO (3). With at least
SALARY_IQR_MIN_SAMPLE (8) disclosed observations, flag midpoints below
P25 minus or above P75 plus SALARY_IQR_MULTIPLIER (1.5) times the interquartile
range. Diagnostics retain valid extremes. No trimming or winsorization occurs.

## Metric evidence

Each scalar record stores a metric ID, value, unit, methodology, population
size, support count, posting IDs, available source links and limitations.
Metric IDs distinguish dimensions and groups. A SHA-256 digest of metric,
sorted supporting IDs, value, unit and eligible count gives a stable evidence ID.
The graph replaces the ledger on recomputation. Membership is checked against
the canonical sample. Missing links are recorded without inventing sources
or duplicating descriptions. The distinct employer metric references all
known-employer postings, while each ranked group references only its members.
Percentage support is the numerator. Disclosed statistics use compensation.salary.*
and units such as INR/annual. Predictions use compensation.estimate.* so they
cannot qualify as employer salary evidence. Salary quartiles reference exactly the
eligible midpoints in their distribution. Join by posting_id for original
values, conversion assumptions, provider identity and source call.

Counts and distributions run over the complete sample in memory. Sorting for
ranking and percentiles is O(n log n). There are no statistical batches or
averaged medians. The CLI benchmark measures demand, normalization, compensation
and evidence generation together, excluding imports, fixture construction,
printing, provider traffic and LangGraph checkpoint overhead.

From backend run `.\.venv\Scripts\python.exe scripts\test_agent.py --analytics-demo`
for a clearly labeled local synthetic benchmark. Use `--offline-demo` for
the separate mocked graph walkthrough.

