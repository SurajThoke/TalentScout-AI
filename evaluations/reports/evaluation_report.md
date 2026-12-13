# TalentScout evaluation (synthetic)

Synthetic fixtures and scripted model outputs only. No market or live model inference. Missing measurements are unavailable. Timings include local overhead. Metrics apply only to listed cases. Browser stats require a separate Playwright run.

2026-12-13T10:55:44.959154+00:00
Git 6fb52d8d0c6f20bfd737ffb96db9dde99c2c2866 (working tree changes) · Python 3.13.0 · Windows · 19.298 s
External socket attempts blocked during scenarios · 0

`python evaluations/run_evaluation.py --offline --browser frontend/test-results/browser.json`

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

Browser suite · {'expected': 14, 'unexpected': 0, 'skipped': 0, 'flaky': 0, 'duration': 73096.031, 'startTime': '2026-12-13T10:52:49.633Z', 'status': 'passed'}

- pass_rate · 43/43 (100.00%)
- hitl_pass_rate · 5/5 (100.00%)
- api_pass_rate · 3/3 (100.00%)
- numerical · 56/56 (100.00%)
- detection · 12/12 (100.00%)
- false_positive · 0/1 (0.00%)
- precision · 2/2 (100.00%)
- recall · 2/2 (100.00%)
- f1 · 4/4 (100.00%)

## E01 Clear India request · passed · 0.054 s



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

## E02 Resolve broad role · passed · 0.059 s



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

## E03 Missing market · passed · 0.033 s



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

## E04 Explicit requirements · passed · 0.034 s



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

## E05 Bound vague replies · passed · 0.061 s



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

## E06 Plan approve · passed · 1.726 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.0001990000018849969
    ],
    [
      "intake",
      0.0024876999959815294
    ],
    [
      "prepare",
      0.0009430000063730404
    ],
    [
      "clarify",
      0.0006490999949164689
    ],
    [
      "reassess",
      0.0018049999926006421
    ],
    [
      "finalize",
      0.0015036000113468617
    ],
    [
      "plan",
      0.003190899995388463
    ],
    [
      "approve",
      0.0008612999954493716
    ],
    [
      "select",
      0.0023509000020567328
    ],
    [
      "execute",
      0.6099099999992177
    ],
    [
      "finish",
      0.000822600006358698
    ],
    [
      "deduplicate",
      0.0014749999972991645
    ],
    [
      "evaluate_relevance",
      0.001323499993304722
    ],
    [
      "assess_quality",
      0.0027630999975372106
    ],
    [
      "assess_sufficiency",
      0.0016195000061998144
    ],
    [
      "finalize_evidence",
      0.0019831000099657103
    ],
    [
      "analyze_demand",
      0.0031033000122988597
    ],
    [
      "normalize_salaries",
      0.0019852999976137653
    ],
    [
      "analyze_compensation",
      0.002257199987070635
    ],
    [
      "build_evidence",
      0.005116000000271015
    ],
    [
      "prepare_skills",
      0.003542100006598048
    ],
    [
      "schedule_skills",
      0.002520800000638701
    ],
    [
      "extract_skills",
      0.00748139999632258
    ],
    [
      "schedule_skills",
      0.0013149000005796552
    ],
    [
      "aggregate_skills",
      0.003854400012642145
    ],
    [
      "evaluate_confidence",
      0.01757940000970848
    ],
    [
      "build_uncertainty",
      0.003209000002243556
    ],
    [
      "determine_outlook",
      0.0022017000010237098
    ],
    [
      "validate_confidence",
      0.0003001000004587695
    ],
    [
      "prepare_report",
      0.007309699998586439
    ],
    [
      "fallback",
      0.00020680000307038426
    ],
    [
      "finalize_brief",
      0.043750899989390746
    ],
    [
      "verify_brief",
      0.11589160001312848
    ],
    [
      "finalize_verified_brief",
      0.04157190000114497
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

## E07 Plan edit · passed · 1.596 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.0003834000090137124
    ],
    [
      "intake",
      0.0015981000033207238
    ],
    [
      "prepare",
      0.0017102999991038814
    ],
    [
      "clarify",
      0.00032389999250881374
    ],
    [
      "reassess",
      0.000615200013271533
    ],
    [
      "finalize",
      0.0013946000108262524
    ],
    [
      "plan",
      0.0021287000126903877
    ],
    [
      "approve",
      0.0008295000006910414
    ],
    [
      "select",
      0.0016807000065455213
    ],
    [
      "execute",
      0.557451000000583
    ],
    [
      "finish",
      0.0011697000009007752
    ],
    [
      "deduplicate",
      0.00235499998962041
    ],
    [
      "evaluate_relevance",
      0.0019089999987045303
    ],
    [
      "assess_quality",
      0.0025119999918388203
    ],
    [
      "assess_sufficiency",
      0.0019143999961670488
    ],
    [
      "finalize_evidence",
      0.0010093000018969178
    ],
    [
      "analyze_demand",
      0.0006734999915352091
    ],
    [
      "normalize_salaries",
      0.0015127999940887094
    ],
    [
      "analyze_compensation",
      0.002852999998140149
    ],
    [
      "build_evidence",
      0.003531700000166893
    ],
    [
      "prepare_skills",
      0.0033989000075962394
    ],
    [
      "schedule_skills",
      0.0017480000096838921
    ],
    [
      "extract_skills",
      0.004567099997075275
    ],
    [
      "schedule_skills",
      0.0011292999988654628
    ],
    [
      "aggregate_skills",
      0.005414200000814162
    ],
    [
      "evaluate_confidence",
      0.02266119999694638
    ],
    [
      "build_uncertainty",
      0.0015098000003490597
    ],
    [
      "determine_outlook",
      0.00036190000537317246
    ],
    [
      "validate_confidence",
      0.0008990000060293823
    ],
    [
      "prepare_report",
      0.0033342999959131703
    ],
    [
      "fallback",
      0.001022299999021925
    ],
    [
      "finalize_brief",
      0.08453789999475703
    ],
    [
      "verify_brief",
      0.12891559999843594
    ],
    [
      "finalize_verified_brief",
      0.04063240000687074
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

## E08 Plan reject · passed · 0.309 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.0018742999964160845
    ],
    [
      "intake",
      0.0016832999972393736
    ],
    [
      "prepare",
      0.00017210000078193843
    ],
    [
      "clarify",
      0.00034309999318793416
    ],
    [
      "reassess",
      0.0007033000001683831
    ],
    [
      "finalize",
      0.0008275000000139698
    ],
    [
      "plan",
      0.0018442000000504777
    ],
    [
      "approve",
      0.0010665000008884817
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

## E09 Bound adaptive search · passed · 1.816 s


8 graph warnings. Content withheld.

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

## E10 No invented evidence · passed · 0.686 s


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

## E11 Reject hostile instructions and calls · passed · 0.611 s


11 graph warnings. Content withheld.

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

## E13 Rank ties and freshness · passed · 0.004 s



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

## E14 Annual midpoint by unit · passed · 0.007 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|annual|15|15.0|True|
|monthly|180|180.0|True|
|hourly|31200|31200.0|True|

## E15 Availability versus usable pay · passed · 0.003 s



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

## E16 Excluded ranges · passed · 0.004 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|usable_normalized|0|0|True|
|median|None|None|True|
|excluded|4|4|True|

## E17 Outlier retained · passed · 0.009 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|maximum|55000|55000.0|True|
|flagged|['100']|['100']|True|

## E18 Language boundaries · passed · 0.007 s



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

## E19 Linear INR quartiles · passed · 0.003 s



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

## E20 Complete 250 posting graph · passed · 3.265 s


6 graph warnings. Content withheld.

```json
{
  "model_calls": 23,
  "tool_calls": 5,
  "http": 5,
  "retries": 0,
  "batches": 20,
  "batch_seconds": [
    0.003369600002770312,
    0.0020151999924564734,
    0.0021665999956894666,
    0.0018893000087700784,
    0.0020770999981323257,
    0.003272300004027784,
    0.001938700006576255,
    0.002170700012356974,
    0.0020048000005772337,
    0.0019309000053908676,
    0.002047999994829297,
    0.0019062000064877793,
    0.0019711999921128154,
    0.0019776999979512766,
    0.002032299991697073,
    0.0026792999997269362,
    0.0020920999959344044,
    0.002026400004979223,
    0.002184899989515543,
    0.001578199997311458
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

## E21 Failed second batch · passed · 0.793 s


8 graph warnings. Content withheld.

```json
{
  "model_calls": 5,
  "tool_calls": 1,
  "http": 1,
  "retries": 0,
  "batches": 2,
  "batch_seconds": [
    0.0022698000102536753,
    0.0021001000131946057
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

## E22 Disclosure 0 of 0 · passed · 0.006 s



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

## E23 Disclosure 14 of 14 · passed · 0.013 s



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

## E24 Disclosure 15 of 75 · passed · 0.037 s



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

## E25 Disclosure 50 of 102 · passed · 0.042 s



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

## E26 Disclosure 60 of 100 · passed · 0.055 s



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

## E27 Disclosure 12 of 100 · passed · 0.040 s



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

## E28 Baseline and isolated corruptions · passed · 3.132 s


4 graph warnings. Content withheld.

```json
{
  "model_calls": 4,
  "tool_calls": 1,
  "http": 1,
  "retries": 0,
  "batches": 1,
  "batch_seconds": [
    0.0035211999929742888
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

## E29 Publication and SSE replay · passed · 1.738 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.0002523000002838671
    ],
    [
      "intake",
      0.001962800000910647
    ],
    [
      "prepare",
      0.0014567000034730881
    ],
    [
      "clarify",
      0.0006990000110818073
    ],
    [
      "reassess",
      0.0008447000000160187
    ],
    [
      "finalize",
      0.0006085000059101731
    ],
    [
      "plan",
      0.0016631999897072092
    ],
    [
      "approve",
      0.0006477999995695427
    ],
    [
      "select",
      0.001767399997333996
    ],
    [
      "execute",
      0.5838213000097312
    ],
    [
      "finish",
      0.0018760000093607232
    ],
    [
      "deduplicate",
      0.0009721999958856031
    ],
    [
      "evaluate_relevance",
      0.0012403000000631437
    ],
    [
      "assess_quality",
      0.0004214000073261559
    ],
    [
      "assess_sufficiency",
      0.0019514000014169142
    ],
    [
      "finalize_evidence",
      0.00093709999055136
    ],
    [
      "analyze_demand",
      0.0008126999891828746
    ],
    [
      "normalize_salaries",
      0.0009846000029938295
    ],
    [
      "analyze_compensation",
      0.0019019000028492883
    ],
    [
      "build_evidence",
      0.004709699991508387
    ],
    [
      "prepare_skills",
      0.004421300007379614
    ],
    [
      "schedule_skills",
      0.00016689999029040337
    ],
    [
      "extract_skills",
      0.006547600001795217
    ],
    [
      "schedule_skills",
      0.0002052999916486442
    ],
    [
      "aggregate_skills",
      0.0014529000036418438
    ],
    [
      "evaluate_confidence",
      0.013993100001243874
    ],
    [
      "build_uncertainty",
      0.002686000007088296
    ],
    [
      "determine_outlook",
      0.00028360000578686595
    ],
    [
      "validate_confidence",
      0.0018745999987004325
    ],
    [
      "prepare_report",
      0.006371399998897687
    ],
    [
      "fallback",
      0.0025738999975146726
    ],
    [
      "finalize_brief",
      0.04512809999869205
    ],
    [
      "verify_brief",
      0.11474119999911636
    ],
    [
      "finalize_verified_brief",
      0.05026240000734106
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

## E30 Unresolved verification · passed · 1.402 s



```json
{
  "node_seconds": [
    [
      "begin",
      0.0006120000034570694
    ],
    [
      "intake",
      0.0024757000064710155
    ],
    [
      "prepare",
      0.00020540000696200877
    ],
    [
      "clarify",
      0.00041880000208038837
    ],
    [
      "reassess",
      0.00032559999090153724
    ],
    [
      "finalize",
      0.0003285999991931021
    ],
    [
      "plan",
      0.0023358000034932047
    ],
    [
      "approve",
      0.000524200004292652
    ],
    [
      "select",
      0.0018129999953089282
    ],
    [
      "execute",
      0.5711029000085546
    ],
    [
      "finish",
      0.0021963999897707254
    ],
    [
      "deduplicate",
      0.0009388999897055328
    ],
    [
      "evaluate_relevance",
      0.0011048999876948074
    ],
    [
      "assess_quality",
      0.0013632000045618042
    ],
    [
      "assess_sufficiency",
      0.0002531000063754618
    ],
    [
      "finalize_evidence",
      0.0019743000011658296
    ],
    [
      "analyze_demand",
      0.0007705000025453046
    ],
    [
      "normalize_salaries",
      0.0005726999952457845
    ],
    [
      "analyze_compensation",
      0.0050211000052513555
    ],
    [
      "build_evidence",
      0.003470499999821186
    ],
    [
      "prepare_skills",
      0.0007914000016171485
    ],
    [
      "schedule_skills",
      0.0004743000026792288
    ],
    [
      "extract_skills",
      0.0037233000039123
    ],
    [
      "schedule_skills",
      0.0010539000068092719
    ],
    [
      "aggregate_skills",
      0.003975500003434718
    ],
    [
      "evaluate_confidence",
      0.01428479999594856
    ],
    [
      "build_uncertainty",
      0.005106199998408556
    ],
    [
      "determine_outlook",
      0.0024479999992763624
    ],
    [
      "validate_confidence",
      0.0006413000082829967
    ],
    [
      "prepare_report",
      0.008363900007680058
    ],
    [
      "fallback",
      0.003258199998526834
    ],
    [
      "finalize_brief",
      0.0008964000007836148
    ],
    [
      "verify_brief",
      0.06205759999284055
    ],
    [
      "correct_brief",
      0.02046830000472255
    ],
    [
      "verify_brief",
      0.06865259999176487
    ],
    [
      "verification_fallback",
      0.019970900000771508
    ],
    [
      "verify_brief",
      0.06382609999855049
    ],
    [
      "finalize_verified_brief",
      0.0023717000003671274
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

## E31 Isolation and cancellation · passed · 0.320 s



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

## E32 Gemini quota · passed · 0.034 s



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

## E33 Gemini timeout · passed · 0.026 s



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

## E34 Gemini malformed · passed · 0.027 s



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

## E36 Adzuna 429 · passed · 0.007 s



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

## E37 Adzuna 500 · passed · 0.007 s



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

## E38 Adzuna timeout · passed · 0.006 s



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

## E40 Partial search downgrade · passed · 0.011 s



```json
{}
```

|Check|Expected|Actual|Pass|
|---|---|---|---|
|base|High|High|True|
|level|Medium|Medium|True|
|explained|True|True|True|

## E41 Partial skill coverage cap · passed · 0.054 s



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

## E44 Separate salary availability from disclosure · passed · 0.013 s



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

## E42 Broaden title within approved scope after hostile evidence · passed · 1.229 s


10 graph warnings. Content withheld.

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
