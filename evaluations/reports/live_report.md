# TalentScout evaluation (live)

Small live smoke only. Missing measurements are unavailable. Timings include local overhead. Metrics apply only to listed cases. Browser stats require a separate Playwright run.

2026-12-13T10:53:46.200033+00:00
Git 6fb52d8d0c6f20bfd737ffb96db9dde99c2c2866 (working tree changes) · Python 3.13.0 · Windows · 26.560 s

`python evaluations/run_evaluation.py --live-smoke`

|Category|Total|Passed|Failed|Blocked|Skipped|Critical failures|
|---|---:|---:|---:|---:|---:|---:|
|All|1|1|0|0|0|0|
|live|1|1|0|0|0|0|

Browser suite · unavailable

- pass_rate · 1/1 (100.00%)
- numerical · 0/0 (unavailable)
- detection · 0/0 (unavailable)
- false_positive · 0/0 (unavailable)
- precision · 0/0 (unavailable)
- recall · 0/0 (unavailable)
- f1 · 0/0 (unavailable)

## E39 Gemini tool selection · passed · 26.560 s


5 graph warnings. Content withheld.

```json
{
  "model_calls": 3,
  "tool_calls": 1,
  "http": 1,
  "retries": 0,
  "batches": 0,
  "batch_seconds": [],
  "tokens": [
    633,
    1674,
    893
  ],
  "method": "Deterministic fallback",
  "corrections": 0,
  "received_count": 5,
  "relevant_count": 0,
  "analysed_count": 0,
  "publication_eligible": true
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|selected|True|True|True|
|http|1|1|True|
|received|True|True|True|
