# Confidence and hiring outlook

Phase 9 runs locally after evidence generation and optional skill extraction.
Policy **9.1** uses application-level evidence-strength heuristics. The labels
do not measure statistical confidence intervals, probability, model accuracy
or market representativeness. Percentages measure observed coverage or frequency.
No provider calls, extra credentials or external benchmarks are involved.

## Policy

The defaults live in `backend/app/analytics/confidence_policy.py`.
Each pair is ordered Medium then High. Set `Settings.confidence_policy` or
supply a JSON object through `CONFIDENCE_POLICY`, for example
`{"version":"9.1-local","sample":[20,60]}`. Give changed policies distinct
versions. Counts must be positive integers and rates in (0, 100]. Both
thresholds must increase strictly. These choices have no empirical calibration.

| Test | Medium minimum | High minimum |
| --- | ---: | ---: |
| Usable postings | 15 | 50 |
| Employer, date, location or overall skill coverage | 50% | 80% |
| Compatible salary coverage, separately by source | 20% | 50% |
| Individual skill support | 5 | 15 |

The weaker of sample and applicable coverage determines the base label.
Falling below either Medium threshold yields Low. Coverage uses full precision.
Zero population gives null coverage. A collected count of zero is observable,
while a median without salaries remains null and unavailable. Missing analysis
receives Low. The summary keeps each assessment and its evidence IDs separately.
There is no averaged score or overall grade.

## What supports a finding

* Demand counts canonical relevant ads once, independent of provider totals.
  Volume and title distribution use that sample. Distinct employer count and
  rankings use postings with identifiable employers, even when many share a name.
  Freshness uses valid dates through the fixed UTC reference. Missing and future
  dates give no support. Location coverage excludes absent and unknown labels.
  Strong support for a collected count says little about unobserved vacancies.
* Primary compensation uses compatible employer-disclosed annual midpoints
  divided by all relevant postings. Missing, malformed, incompatible, unknown
  source and estimated observations cannot increase that numerator. The separate
  estimate series has a Medium ceiling because predictions cannot establish
  offers. Annualization assumptions and flagged ranges or outliers cap the
  affected series at Medium. Exclusions already reduce coverage and receive
  no additional penalty. Disclosure may be selective.
* Skill coverage uses validated successes over all relevant ads, including
  ineligible ads in the denominator. The eligible-only rate is stored separately.
  Failed and unprocessed ads provide no evidence of absence. Unresolved failures,
  unprocessed work or shortening at least 50% of successfully analysed descriptions
  cap extraction at Medium. Recovered attempts remain visible without a penalty.
  Mentioned, required and preferred findings use distinct supporting postings
  among successes and cannot exceed extraction confidence. Quotes support
  mentions, while interpretation can still be wrong. These data describe
  advertised requirements and reveal nothing about candidate skills.

Partial or failed retrieval, unresolved relevance or a missed search minimum
cap affected sample-based analyses at Medium. Exhausted budgets are recorded
when they prevent completion. Successful adaptive broadening alone has no
penalty. Caps apply once even with several reasons. A small sample can already
be Low before a cap. Base and final labels, rules and reasons remain inspectable.

## Validation and limitations

Local checks reconstruct expected records from the canonical sample, normalized
salary rows and validated batches using the existing analytics builders.
They compare metric keys, values, units, support IDs and counts, denominators,
references and excerpts. A missing, duplicated or inconsistent required record
forces the affected assessment to Low, clears its citations and raises a warning.
Independent findings remain usable. These checks cannot audit provider truth,
recover omitted ads or validate the meaning of every extracted mention.
Final report claim verification is deferred to Phase 11.

Limitations carry a stable category and description hash, severity, affected
metrics, counts and evidence IDs. Shared issues merge and major issues appear
first, with validation failures prioritized. The CLI surfaces major issues.
The [state diagram](state_design.md) shows the four replacement steps and
checkpoint ownership. Replaying them replaces assessments and limitations.

## Hiring outlook

The only available evidence describes employer demand. The outlook cites
validated observed volume, identifiable employer count and seven-day activity
with dated support when available. Missing data supply no directional signal.
There is no matched supply series or defensible cross-market comparison.
Policy 9.1 therefore always returns one provisional **Competitive** label with
**Low** confidence in actual hiring difficulty, including for an empty sample.
This is a neutral fallback. Neither high nor low volume, salary disclosure,
nor a skill combination establishes scarcity, competition intensity, hiring
time, acceptance rates or success. Favourable and Hard to fill remain reserved
for a future policy requiring comparable evidence and a documented baseline.

## Synthetic examples

* 82 identified employer postings out of 100 give High employer ranking
  confidence absent other concerns. The number of distinct employers can be lower.
* 24 usable disclosures out of 100 give Medium compensation confidence.
* 12 successful extractions out of 60 give Low extraction confidence even if
  all 12 eligible descriptions succeeded. Three mentions give Low support.

From the repository root run
`.\backend\.venv\Scripts\python.exe backend\scripts\test_agent.py --confidence-demo`.
This fixture mocks both providers. Phase 8 live Gemini extraction verification
remains pending due to quota availability. No market brief is generated.
