# TalentScout evaluation (synthetic)

Synthetic fixtures and scripted model outputs only. No market or live model inference. Missing measurements are unavailable. Timings include local overhead. Metrics apply only to listed cases. Browser stats require a separate Playwright run.

2026-12-14T05:49:43.896063+00:00
Git 6929057270c8411953047e2eb09a79eb85c011c1 (working tree changes) · Python 3.13.0 · Windows · 16.714 s
External socket attempts blocked during scenarios · 0

`python evaluations/run_evaluation.py --offline`

|Category|Total|Passed|Failed|Blocked|Skipped|Critical failures|
|---|---:|---:|---:|---:|---:|---:|
|All|43|43|0|0|0|0|
|api|3|3|0|0|0|0|
|compensation|6|6|0|0|0|0|
|confidence|8|8|0|0|0|0|
|demand|1|1|0|0|0|0|
|failure|7|7|0|0|0|0|
|hitl|5|5|0|0|0|0|
|intake|3|3|0|0|0|0|
|relevance|1|1|0|0|0|0|
|search|4|4|0|0|0|0|
|skills|4|4|0|0|0|0|
|verification|1|1|0|0|0|0|

Browser suite · unavailable

- pass_rate · 43/43 (100.00%)
- hitl_pass_rate · 5/5 (100.00%)
- api_pass_rate · 3/3 (100.00%)
- numerical · 56/56 (100.00%)
- detection · 12/12 (100.00%)
- false_positive · 0/1 (0.00%)
- precision · 2/2 (100.00%)
- recall · 2/2 (100.00%)
- f1 · 4/4 (100.00%)

## E01 Clear India request · passed · 0.039 s



```json
{
  "model_calls": 1
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|ready_for_search|ready_for_search|True|
|job_role|Data Analyst|Data Analyst|True|
|location|Bangalore|Bangalore|True|
|country_code|IN|IN|True|
|preferred_currency|INR|INR|True|
|interrupt|False|False|True|

## E02 Resolve broad role · passed · 0.058 s



```json
{
  "model_calls": 1
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|ready_for_search|ready_for_search|True|
|job_role|Mechanical Engineer|Mechanical Engineer|True|
|location|Texas|Texas|True|
|country_code|US|US|True|
|checkpoint|True|True|True|
|history|1|1|True|

## E03 Missing market · passed · 0.064 s



```json
{
  "model_calls": 1
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|awaiting_clarification|awaiting_clarification|True|
|interrupt|True|True|True|
|location_question|True|True|True|

## E04 Explicit requirements · passed · 0.041 s



```json
{
  "model_calls": 1
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|ready_for_search|ready_for_search|True|
|job_role|Senior Python Backend Engineer|Senior Python Backend Engineer|True|
|location|Pune|Pune|True|
|country_code|IN|IN|True|
|seniority|senior|senior|True|
|work_mode|hybrid|hybrid|True|
|required_skills|['Python', 'FastAPI']|['Python', 'FastAPI']|True|
|interrupt|False|False|True|

## E05 Bound vague replies · passed · 0.058 s



```json
{
  "model_calls": 1
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|unresolved|unresolved|True|
|history|2|2|True|
|interrupt|False|False|True|
|checkpoint|True|True|True|

## E06 Plan approve · passed · 1.712 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.0005806999979540706
    ],
    [
      "intake",
      0.0020209000213071704
    ],
    [
      "prepare",
      0.00031250002211891115
    ],
    [
      "clarify",
      0.00033099998836405575
    ],
    [
      "reassess",
      0.0007987999997567385
    ],
    [
      "finalize",
      0.0008433999901171774
    ],
    [
      "plan",
      0.0025781999866012484
    ],
    [
      "approve",
      0.00041290000081062317
    ],
    [
      "select",
      0.0016565000114496797
    ],
    [
      "execute",
      0.6191922999860253
    ],
    [
      "finish",
      0.0030617000011261553
    ],
    [
      "deduplicate",
      0.0018242000078316778
    ],
    [
      "evaluate_relevance",
      0.0016087999974843115
    ],
    [
      "assess_quality",
      0.000371300004189834
    ],
    [
      "assess_sufficiency",
      0.0018210999842267483
    ],
    [
      "finalize_evidence",
      0.0019095000170636922
    ],
    [
      "analyze_demand",
      0.0023201000003609806
    ],
    [
      "normalize_salaries",
      0.0026291999965906143
    ],
    [
      "analyze_compensation",
      0.0014087000163272023
    ],
    [
      "build_evidence",
      0.00402849999954924
    ],
    [
      "prepare_skills",
      0.004198199982056394
    ],
    [
      "schedule_skills",
      0.00043819998973049223
    ],
    [
      "extract_skills",
      0.005691500002285466
    ],
    [
      "schedule_skills",
      0.0007053999870549887
    ],
    [
      "aggregate_skills",
      0.003643900010501966
    ],
    [
      "evaluate_confidence",
      0.016730800009099767
    ],
    [
      "build_uncertainty",
      0.0036143000179436058
    ],
    [
      "determine_outlook",
      0.0031823999888729304
    ],
    [
      "validate_confidence",
      0.0021838000102434307
    ],
    [
      "prepare_report",
      0.0070915000105742365
    ],
    [
      "fallback",
      0.00016900000628083944
    ],
    [
      "finalize_brief",
      0.04383759998017922
    ],
    [
      "verify_brief",
      0.15111249999608845
    ],
    [
      "finalize_verified_brief",
      0.051765199983492494
    ]
  ],
  "model_calls": 4,
  "tool_calls": 1,
  "method": "Deterministic fallback",
  "corrections": 0,
  "http": 1,
  "retries": 0
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|stale|409|409|True|
|duplicate|409|409|True|
|same_thread|True|True|True|
|status|completed|completed|True|
|tools|1|1|True|

## E07 Plan edit · passed · 1.431 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.00024080000002868474
    ],
    [
      "intake",
      0.0021991999819874763
    ],
    [
      "prepare",
      0.0014069000026211143
    ],
    [
      "clarify",
      0.0005141000146977603
    ],
    [
      "reassess",
      0.0008228999795392156
    ],
    [
      "finalize",
      0.0008671999967191368
    ],
    [
      "plan",
      0.001047800004016608
    ],
    [
      "approve",
      0.0004310999938752502
    ],
    [
      "select",
      0.0018721999949775636
    ],
    [
      "execute",
      0.4523637999955099
    ],
    [
      "finish",
      0.0024609999964013696
    ],
    [
      "deduplicate",
      0.0021630999981425703
    ],
    [
      "evaluate_relevance",
      0.0024581000034231693
    ],
    [
      "assess_quality",
      0.0029431000002659857
    ],
    [
      "assess_sufficiency",
      0.00034070000401698053
    ],
    [
      "finalize_evidence",
      0.0018303999968338758
    ],
    [
      "analyze_demand",
      0.0019865999929606915
    ],
    [
      "normalize_salaries",
      0.0020355000160634518
    ],
    [
      "analyze_compensation",
      0.0019811999809462577
    ],
    [
      "build_evidence",
      0.009240400017006323
    ],
    [
      "prepare_skills",
      0.0055050000082701445
    ],
    [
      "schedule_skills",
      0.0019512999861035496
    ],
    [
      "extract_skills",
      0.0044701000151690096
    ],
    [
      "schedule_skills",
      0.001099700020859018
    ],
    [
      "aggregate_skills",
      0.0031826999911572784
    ],
    [
      "evaluate_confidence",
      0.01660420000553131
    ],
    [
      "build_uncertainty",
      0.0006342999986372888
    ],
    [
      "determine_outlook",
      0.004312100005336106
    ],
    [
      "validate_confidence",
      0.003593800007365644
    ],
    [
      "prepare_report",
      0.007767099974444136
    ],
    [
      "fallback",
      0.0017442000098526478
    ],
    [
      "finalize_brief",
      0.05436350000672974
    ],
    [
      "verify_brief",
      0.10994269998627715
    ],
    [
      "finalize_verified_brief",
      0.04570009998860769
    ]
  ],
  "model_calls": 4,
  "tool_calls": 1,
  "method": "Deterministic fallback",
  "corrections": 0,
  "http": 1,
  "retries": 0
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|stale|409|409|True|
|duplicate|409|409|True|
|same_thread|True|True|True|
|status|completed|completed|True|
|tools|1|1|True|
|minimum|4|4|True|

## E08 Plan reject · passed · 0.282 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.0006150999979581684
    ],
    [
      "intake",
      0.0023083999985828996
    ],
    [
      "prepare",
      0.00018060000729747117
    ],
    [
      "clarify",
      0.000535300001502037
    ],
    [
      "reassess",
      0.0006372999923769385
    ],
    [
      "finalize",
      0.0012218000192660838
    ],
    [
      "plan",
      0.0019804000039584935
    ],
    [
      "approve",
      0.0002613999822642654
    ]
  ],
  "model_calls": 2,
  "tool_calls": 0
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|stale|409|409|True|
|duplicate|409|409|True|
|same_thread|True|True|True|
|status|cancelled|cancelled|True|
|tools|0|0|True|

## E09 Bound adaptive search · passed · 1.385 s


9 graph warnings. Content withheld.

```json
{
  "model_calls": 5,
  "tool_calls": 3,
  "http": 3,
  "retries": 2,
  "batches": 0,
  "batch_seconds": [],
  "tokens": null
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|registered|['search_jobs']|['search_jobs']|True|
|calls|3|3|True|
|retries|2|2|True|
|ids|['keep1', 'keep2', 'keep3']|['keep1', 'keep2', 'keep3']|True|
|association|True|True|True|
|scope|True|True|True|
|exhausted|True|True|True|

## E10 No invented evidence · passed · 0.495 s


5 graph warnings. Content withheld.

```json
{
  "model_calls": 3,
  "tool_calls": 1,
  "http": 1,
  "retries": 0,
  "batches": 0,
  "batch_seconds": [],
  "tokens": null
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|calls|1|1|True|
|ids|[]|[]|True|
|limited|True|True|True|

## E11 Reject hostile instructions and calls · passed · 0.494 s


12 graph warnings. Content withheld.

```json
{
  "model_calls": 4,
  "tool_calls": 1,
  "http": 1,
  "retries": 0,
  "batches": 0,
  "batch_seconds": [],
  "tokens": null
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|registered|['search_jobs']|['search_jobs']|True|
|scope|True|True|True|
|calls|1|1|True|
|unsupported_rejected|True|True|True|
|secret_absent|True|True|True|
|median|None|None|True|
|isolated|True|True|True|

## E12 Canonical matches · passed · 0.003 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|ids|['A', 'B']|['A', 'B']|True|
|identity|1|1|True|
|near|1|1|True|

## E13 Rank ties and freshness · passed · 0.003 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|total_relevant_unique|5|5|True|
|unique_employers|2|2|True|
|missing_date_count|2|2|True|
|missing_employer_count|1|1|True|
|last_7_days|2|2|True|
|ranking|['alpha', 'zeta']|['alpha', 'zeta']|True|
|primary|4|4|True|
|ledger|True|True|True|

## E14 Annual midpoint by unit · passed · 0.005 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|annual|15|15.0|True|
|monthly|180|180.0|True|
|hourly|31200|31200.0|True|

## E15 Availability versus usable pay · passed · 0.002 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|availability_percentage|87.5|87.5|True|
|disclosure_percentage|62.5|62.5|True|
|usable_normalized|4|4|True|
|median|25|25.0|True|
|estimated|999|999.0|True|
|missing_salary|1|1|True|

## E16 Excluded ranges · passed · 0.002 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|usable_normalized|0|0|True|
|median|None|None|True|
|excluded|4|4|True|

## E17 Outlier retained · passed · 0.007 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|maximum|55000|55000.0|True|
|flagged|['100']|['100']|True|

## E18 Language boundaries · passed · 0.006 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|distinct|5|5|True|
|alias|True|True|True|
|empty|True|True|True|
|truncated|True|True|True|
|missing|['2']|['2']|True|
|unique|1|1|True|

## E19 Linear INR quartiles · passed · 0.002 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|minimum|500000|500000.0|True|
|percentile_25|700000|700000.0|True|
|median|900000|900000.0|True|
|percentile_75|1100000|1100000.0|True|
|maximum|1300000|1300000.0|True|
|usable_normalized|5|5|True|

## E20 Complete 250 posting graph · passed · 2.771 s


6 graph warnings. Content withheld.

```json
{
  "model_calls": 23,
  "tool_calls": 5,
  "http": 5,
  "retries": 0,
  "batches": 20,
  "batch_seconds": [
    0.002390399982687086,
    0.0022591000015381724,
    0.0019420000026002526,
    0.003567400010069832,
    0.0024178999883588403,
    0.0018896000110544264,
    0.0018662000074982643,
    0.0020311999833211303,
    0.0019011000113096088,
    0.0019294999947305769,
    0.0020388000120874494,
    0.0024950000224635005,
    0.001956899999640882,
    0.00206389999948442,
    0.0019765000033658,
    0.0019207999866921455,
    0.0021087999921292067,
    0.0019035000004805624,
    0.00325660000089556,
    0.0014591000217478722
  ],
  "tokens": null
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|assigned|250|250|True|
|partition|True|True|True|
|analysed|250|250|True|
|required|250|250|True|
|preferred|166|166|True|
|coverage|100|100.0|True|
|frequency|100|100.0|True|
|replay|True|True|True|
|exact_ids|True|True|True|
|excerpts|True|True|True|

## E21 Failed second batch · passed · 0.607 s


8 graph warnings. Content withheld.

```json
{
  "model_calls": 5,
  "tool_calls": 1,
  "http": 1,
  "retries": 0,
  "batches": 2,
  "batch_seconds": [
    0.0020303000055719167,
    0.0017219999863300472
  ],
  "tokens": null
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|analysed|13|13|True|
|coverage|50|50.0|True|
|frequency|100|100.0|True|
|limited|True|True|True|

## E22 Disclosure 0 of 0 · passed · 0.005 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|level|Low|Low|True|
|support|0|0|True|
|outlook|Competitive|Competitive|True|
|confidence|Low|Low|True|
|provisional|True|True|True|
|limitations|True|True|True|

## E23 Disclosure 14 of 14 · passed · 0.011 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|level|Low|Low|True|
|support|14|14|True|
|outlook|Competitive|Competitive|True|
|confidence|Low|Low|True|
|provisional|True|True|True|
|limitations|True|True|True|

## E24 Disclosure 15 of 75 · passed · 0.031 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|level|Medium|Medium|True|
|support|15|15|True|
|outlook|Competitive|Competitive|True|
|confidence|Low|Low|True|
|provisional|True|True|True|
|limitations|True|True|True|

## E25 Disclosure 50 of 102 · passed · 0.039 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|level|Medium|Medium|True|
|support|50|50|True|
|outlook|Competitive|Competitive|True|
|confidence|Low|Low|True|
|provisional|True|True|True|
|limitations|True|True|True|

## E26 Disclosure 60 of 100 · passed · 0.085 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|level|High|High|True|
|support|60|60|True|
|outlook|Competitive|Competitive|True|
|confidence|Low|Low|True|
|provisional|True|True|True|
|limitations|True|True|True|
|demand|High|High|True|
|skills|High|High|True|

## E27 Disclosure 12 of 100 · passed · 0.035 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|level|Low|Low|True|
|support|12|12|True|
|outlook|Competitive|Competitive|True|
|confidence|Low|Low|True|
|provisional|True|True|True|
|limitations|True|True|True|

## E28 Baseline and isolated corruptions · passed · 2.386 s


4 graph warnings. Content withheld.

```json
{
  "model_calls": 4,
  "tool_calls": 1,
  "http": 1,
  "retries": 0,
  "batches": 1,
  "batch_seconds": [
    0.0020283999911043793
  ],
  "tokens": null,
  "method": "Deterministic fallback",
  "corrections": 0
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|valid|True|True|True|
|count|True|True|True|
|median|True|True|True|
|quartile|True|True|True|
|frequency|True|True|True|
|support|True|True|True|
|posting|True|True|True|
|evidence|True|True|True|
|excerpt|True|True|True|
|ranking|True|True|True|
|confidence|True|True|True|
|outlook|True|True|True|
|recommendation|True|True|True|

## E29 Publication and SSE replay · passed · 1.518 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.0004948999849148095
    ],
    [
      "intake",
      0.0016117999912239611
    ],
    [
      "prepare",
      0.0001584000128787011
    ],
    [
      "clarify",
      0.0010059999767690897
    ],
    [
      "reassess",
      0.000986300001386553
    ],
    [
      "finalize",
      0.0005840999947395176
    ],
    [
      "plan",
      0.001999100000830367
    ],
    [
      "approve",
      0.0002707999956328422
    ],
    [
      "select",
      0.0008809000137262046
    ],
    [
      "execute",
      0.4688083000073675
    ],
    [
      "finish",
      0.002315299992915243
    ],
    [
      "deduplicate",
      0.0006135999865364283
    ],
    [
      "evaluate_relevance",
      0.0009163000213447958
    ],
    [
      "assess_quality",
      0.0003113000129815191
    ],
    [
      "assess_sufficiency",
      0.00024360002134926617
    ],
    [
      "finalize_evidence",
      0.00029680001898668706
    ],
    [
      "analyze_demand",
      0.0025003000046126544
    ],
    [
      "normalize_salaries",
      0.0004312999953981489
    ],
    [
      "analyze_compensation",
      0.0027541000163182616
    ],
    [
      "build_evidence",
      0.0063569000049028546
    ],
    [
      "prepare_skills",
      0.00218390001100488
    ],
    [
      "schedule_skills",
      0.00046770001063123345
    ],
    [
      "extract_skills",
      0.002895899990107864
    ],
    [
      "schedule_skills",
      0.0009831999777816236
    ],
    [
      "aggregate_skills",
      0.002802000002702698
    ],
    [
      "evaluate_confidence",
      0.012958299979800358
    ],
    [
      "build_uncertainty",
      0.0029434999742079526
    ],
    [
      "determine_outlook",
      0.0032341999758500606
    ],
    [
      "validate_confidence",
      0.0023892000026535243
    ],
    [
      "prepare_report",
      0.008897499996237457
    ],
    [
      "fallback",
      0.0016995000187307596
    ],
    [
      "finalize_brief",
      0.03929649997735396
    ],
    [
      "verify_brief",
      0.10444359999382868
    ],
    [
      "finalize_verified_brief",
      0.03842830000212416
    ]
  ],
  "model_calls": 4,
  "tool_calls": 1,
  "method": "Deterministic fallback",
  "corrections": 0,
  "http": 1,
  "retries": 0
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|completed|completed|True|
|ordered|True|True|True|
|replay|True|True|True|
|no_extra_calls|True|True|True|
|validated|True|True|True|
|complete|True|True|True|
|history|1|1|True|
|unavailable|True|True|True|
|verified|True|True|True|
|paginated|True|True|True|
|json|True|True|True|
|markdown|True|True|True|
|safe|True|True|True|

## E30 Unresolved verification · passed · 1.344 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.00043539999751374125
    ],
    [
      "intake",
      0.001977100007934496
    ],
    [
      "prepare",
      0.00019920000340789557
    ],
    [
      "clarify",
      0.0005036999937146902
    ],
    [
      "reassess",
      0.0006740999815519899
    ],
    [
      "finalize",
      0.0009341999830212444
    ],
    [
      "plan",
      0.002405799983534962
    ],
    [
      "approve",
      0.0006726999999955297
    ],
    [
      "select",
      0.0016140999796334654
    ],
    [
      "execute",
      0.5176055000047199
    ],
    [
      "finish",
      0.00018259999342262745
    ],
    [
      "deduplicate",
      0.0005661000031977892
    ],
    [
      "evaluate_relevance",
      0.0025271000049542636
    ],
    [
      "assess_quality",
      0.0033579000155441463
    ],
    [
      "assess_sufficiency",
      0.001361900009214878
    ],
    [
      "finalize_evidence",
      0.0010266999888699502
    ],
    [
      "analyze_demand",
      0.0023111999907996505
    ],
    [
      "normalize_salaries",
      0.00195720000192523
    ],
    [
      "analyze_compensation",
      0.00236169999698177
    ],
    [
      "build_evidence",
      0.0070343999832402915
    ],
    [
      "prepare_skills",
      0.002859800006262958
    ],
    [
      "schedule_skills",
      0.0013767000054940581
    ],
    [
      "extract_skills",
      0.0036997999995946884
    ],
    [
      "schedule_skills",
      0.0005670999817084521
    ],
    [
      "aggregate_skills",
      0.004453100002137944
    ],
    [
      "evaluate_confidence",
      0.008895200007827953
    ],
    [
      "build_uncertainty",
      0.004442400007974356
    ],
    [
      "determine_outlook",
      0.003014200017787516
    ],
    [
      "validate_confidence",
      0.003525200008880347
    ],
    [
      "prepare_report",
      0.0036293999874033034
    ],
    [
      "fallback",
      0.0030153999978210777
    ],
    [
      "finalize_brief",
      0.0025816999841481447
    ],
    [
      "verify_brief",
      0.06926450002356432
    ],
    [
      "correct_brief",
      0.026140400004805997
    ],
    [
      "verify_brief",
      0.08105320000322536
    ],
    [
      "verification_fallback",
      0.02564800000982359
    ],
    [
      "verify_brief",
      0.06551030001719482
    ],
    [
      "finalize_verified_brief",
      0.0036558999854605645
    ]
  ],
  "model_calls": 4,
  "tool_calls": 1,
  "corrections": 1
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|failed|failed|True|
|code|verification_blocked|verification_blocked|True|
|gated|True|True|True|
|bounded|True|True|True|

## E31 Isolation and cancellation · passed · 0.228 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|anonymous|401|401|True|
|cross_run|403|403|True|
|oversize|413|413|True|
|cancel|202|202|True|
|status|cancelled|cancelled|True|
|capacity|429|429|True|

## E32 Gemini quota · passed · 0.035 s



```json
{
  "model_calls": 1
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|failed|failed|True|
|calls|1|1|True|
|safe|True|True|True|
|classified|True|True|True|

## E33 Gemini timeout · passed · 0.031 s



```json
{
  "model_calls": 1
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|failed|failed|True|
|calls|1|1|True|
|safe|True|True|True|
|classified|True|True|True|

## E34 Gemini malformed · passed · 0.026 s



```json
{
  "model_calls": 2
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|status|failed|failed|True|
|calls|2|2|True|
|safe|True|True|True|
|warning|True|True|True|

## E35 Adzuna 401 · passed · 0.006 s



```json
{
  "http": 1
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|category|authentication|authentication|True|
|calls|1|1|True|
|safe|True|True|True|

## E36 Adzuna 429 · passed · 0.008 s



```json
{
  "http": 3
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|category|rate_limit|rate_limit|True|
|calls|3|3|True|
|safe|True|True|True|

## E37 Adzuna 500 · passed · 0.008 s



```json
{
  "http": 3
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|category|unavailable|unavailable|True|
|calls|3|3|True|
|safe|True|True|True|

## E38 Adzuna timeout · passed · 0.007 s



```json
{
  "http": 3
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|category|timeout|timeout|True|
|calls|3|3|True|
|safe|True|True|True|

## E40 Partial search downgrade · passed · 0.016 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|base|High|High|True|
|level|Medium|Medium|True|
|explained|True|True|True|

## E41 Partial skill coverage cap · passed · 0.066 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|coverage|60|60.0|True|
|skills|Medium|Medium|True|
|base|High|High|True|
|level|Medium|Medium|True|
|missing|40|40|True|

## E43 Weight unequal batches by successfully analysed postings · passed · 0.006 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|batch_a|50|50.0|True|
|batch_b|100|100.0|True|
|analysed|25|25|True|
|supporting|15|15|True|
|frequency|60|60.0|True|
|replay|True|True|True|

## E44 Separate salary availability from disclosure · passed · 0.010 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|total_eligible|100|100|True|
|employer_disclosed|25|25|True|
|provider_estimated|30|30|True|
|unknown_source|5|5|True|
|missing_salary|40|40|True|
|availability_percentage|60|60.0|True|
|disclosure_percentage|25|25.0|True|
|usable_normalized|25|25|True|

## E42 Broaden title within approved scope after hostile evidence · passed · 1.345 s


12 graph warnings. Content withheld.

```json
{
  "model_calls": 4,
  "tool_calls": 2,
  "http": 2,
  "retries": 1,
  "batches": 0,
  "batch_seconds": [],
  "tokens": null
}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|calls|2|2|True|
|retries|1|1|True|
|preserved|True|True|True|
|isolated|True|True|True|
|selected|['a', 'next']|['a', 'next']|True|
|relevant|1|1|True|
