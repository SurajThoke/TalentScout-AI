# TalentScout agent state

## Implemented through Phase 11

The [interactive graph](human_in_the_loop.md) uses AgentState with InMemorySaver.
AgentService creates a run and thread. Begin sets running. Intake and reassess
write hiring_request, clarification_assessment and measured provider_usage.
Prepare increments clarification_round and sets awaiting_clarification.
Clarify records the validated exchange after interrupt returns. Reassess
marks the exchange resolved only when the request passes all checks.
Finalize writes the validated ResearchReadyRequest, assumptions and ready_for_search.
Unresolved requests end with a warning. Planning and retrieval use the same
checkpoint chain. See [search and tool calling](search_and_tool_calling.md).
The [evidence preparation nodes](adaptive_search_and_data_quality.md) reuse this chain.
The outer status preserves retrieval_complete or failed for existing callers.
Read dataset.status for evidence_ready or no_evidence. The separate analytics_status
becomes analytics_ready or partial after [local calculations](analytics_methodology.md).
An empty sample still has valid counts. No node sets completed.

```mermaid
flowchart TD
    Start --> Intake --> Assess
    Assess -->|ambiguous| Prepare --> Clarify --> Reassess --> Assess
    Assess -->|ready| Finalize --> Plan
    Plan -->|review enabled| Approve
    Plan -->|review disabled| Select
    Approve -->|approved or edited| Select
    Approve -->|cancel| Cancelled
    Select -->|one correction| Select
    Select -->|valid calls| Execute[Execute and normalize one page]
    Execute -->|queued| Execute
    Select -->|no valid calls| Finish
    Execute -->|stop| Finish
    Finish --> Deduplicate --> EvaluateRelevance --> AssessQuality --> AssessSufficiency
    AssessSufficiency -->|minimum met or blocked| FinalizeEvidence
    AssessSufficiency -->|short and resources available| Adapt
    Adapt -->|permitted pages| Select
    Adapt -->|no useful change| FinalizeEvidence
    FinalizeEvidence --> AnalyzeDemand --> NormalizeSalaries
    NormalizeSalaries --> AnalyzeCompensation --> BuildEvidence
    BuildEvidence -->|disabled| EvaluateConfidence
    BuildEvidence -->|enabled| PrepareSkills --> ScheduleSkills
    ScheduleSkills -->|bounded Send wave| ExtractSkills
    ExtractSkills -->|fan in| ScheduleSkills
    ScheduleSkills -->|done or blocked| AggregateSkills --> EvaluateConfidence
    EvaluateConfidence --> BuildUncertainty --> DetermineOutlook --> ValidateConfidence
    ValidateConfidence -->|reports disabled| End
    ValidateConfidence -->|reports enabled| PrepareReport
    PrepareReport -->|eligible| GenerateBrief --> ValidateBrief
    PrepareReport -->|offline or blocked| Fallback
    ValidateBrief -->|one correction| GenerateBrief
    ValidateBrief -->|failed| Fallback --> FinalizeBrief
    ValidateBrief -->|accepted| FinalizeBrief
    FinalizeBrief --> VerifyBrief
    VerifyBrief -->|first failure| CorrectBrief --> VerifyBrief
    VerifyBrief -->|second failure| VerificationFallback --> VerifyBrief
    VerifyBrief -->|eligible or exhausted| FinalizeVerifiedBrief
    FinalizeVerifiedBrief -->|eligible| Export --> End
    FinalizeVerifiedBrief -->|blocked| Diagnostics --> End
```

[Skill intelligence](skill_intelligence.md) runs on dataset.postings. The retrieval
dataset remains a snapshot. AggregateSkills updates the top-level quality report,
preserves demand and compensation evidence, and replaces the skills.* metrics.
A populated skill_analysis marks the end of this optional stage.

[Confidence and hiring outlook](confidence_and_hiring_outlook.md) consume the
same checkpoint on both paths. A validated confidence_summary indicates that
report inputs are ready. [Report generation](report_generation.md) runs in the
same checkpoint chain when enabled. A brief_generated candidate proceeds to
[verification](evidence_verification.md). Terminal report.status is published or
blocked. The outer retrieval status remains unchanged.

## Future pipeline

The following diagram sketches the longer pipeline after initial retrieval.

```mermaid
flowchart TD
    Start --> Intake --> Assess
    Assess -->|missing or ambiguous| Clarify[Pause for answers]
    Clarify --> Intake
    Assess -->|ready| Plan --> Approve[Pause for plan review]
    Approve -->|revise| Plan
    Approve -->|approved| Search --> Filter
    Filter -->|too few and retries left| Broaden --> Search
    Filter -->|sample ready or exhausted| Analyse
    Analyse --> Demand
    Analyse --> Compensation
    Analyse --> Batches[Parallel skill batches]
    Batches --> Skills
    Demand --> Evidence
    Compensation --> Evidence
    Skills --> Evidence
    Filter --> Quality
    Skills --> Quality
    Quality --> Evidence
    Evidence --> Confidence --> Uncertainty --> Outlook --> Validate --> Draft --> Enrich --> Verify
    Verify -->|verified| Publish
    Verify -->|unresolved| Review
```

## Ownership

TypedDict gives each graph channel a name and type while letting a node submit only its changed keys. Pydantic validates nested domain objects at intake, provider mapping, model output and persistence boundaries. A TypedDict alone performs no runtime validation. Use TypeAdapter(AgentState) for full JSON snapshots. Use a single owner for each replacement channel per graph step.

| State field | Writer | Readers | Update | Purpose |
|---|---|---|---|---|
| run_id | Start | All | Set once | Correlate one execution |
| thread_id | Start | Resume, monitor | Set once | Select the session checkpoint chain |
| status | Coordinator | UI, router | Replace | Distinguish pauses, work and terminal states |
| created_at | Start | Monitor, publish | Set once | UTC start time |
| original_input | Start | Intake, enrich | Set once | Preserve user wording |
| hiring_request | Intake | Assess, plan | Replace | Capture interpreted fields without guessing |
| clarification_assessment | Assess | Router, clarify | Replace | Decide whether to pause |
| clarification_history | Clarify | Intake, enrich | Replace by round snapshot | Preserve questions and answers |
| clarification_round | Clarify | Assess, router | Replace | Bound repeated interactions |
| plan_fallback | Plan | CLI | Replace | Identify deterministic planning |
| selection_rounds, seen_call_ids | Select | Select, router | Replace | Bound selection and reject replay |
| pending_calls | Select, execute, finish | Execute | Replace | Validated sequential queue |
| tool_summaries | Execute | Select, router | Replace | Page history and paired call IDs without artifacts |
| stop_reason | Select, execute, finish | Router, CLI | Replace | Explain partial runs and completion |
| plan_approval | Approve | Router, search | Replace | Record edits and explicit consent |
| search_plan | Plan, approve | Search, relevance | Replace | Frozen scope and thresholds |
| search_attempts | Search coordinator | Broaden, enrich | Replace by attempt snapshot | Distinguish provider totals from sample yield |
| search_retry_count, strategy, adjustment | Adapt | Select | Replace | Logical retry and allowed pages |
| attempt_started | Select, adapt | Assess sufficiency | Replace | Monotonic timer within the service process |
| observations | Execute | Deduplicate | Cumulative snapshot | Normalized records with call and attempt numbers |
| canonical, duplicates | Deduplicate | Relevance, quality | Replace | Winners and decision provenance |
| assessments | Evaluate relevance | Quality, adapt | Replace | One assessment per canonical ID |
| attempts, sufficiency | Assess sufficiency | Adapt, finalize evidence | Replace | Batch measurements and remaining budgets |
| dataset | Finalize evidence | CLI | Replace | Validated evidence with source call IDs and diagnostics |
| raw_postings | Execute | Filter, quality | Replace | Normalized postings keyed by exact ID before storage |
| relevant_postings | Filter | Analyse, quality, verify | Replace | Unique sample keyed logically by posting ID |
| skill_plan | Prepare and schedule skills | Send, aggregate | Replace | Submitted text, original batches, pending and active IDs, blocked and truncated IDs, budget |
| batch_results | Extract skills | Scheduler, aggregate skills | Merge by batch ID | Collect independent extraction results |
| analysis_reference | Analyze demand | Demand, evidence | Set once | UTC timestamp of evidence finalization |
| analytics_status | Build evidence | CLI, consumers | Replace | Distinguish analytics readiness from retrieval status |
| demand_analysis | Analyze demand | Build evidence, CLI | Replace | Ranked groups, distributions and membership |
| normalized_salaries | Normalize salaries | Analyze compensation, build evidence | Replace | One record per retained posting including exclusions |
| compensation_analysis | Compensation | Evidence, enrich | Replace | Retain comparable statistics and exclusions |
| skill_analysis | Aggregate skills | Evidence, quality | Replace | Track skill frequencies and failures |
| data_quality | Quality, aggregate skills | Evidence, enrich | Replace | Show missingness and coverage |
| evidence_records | Build evidence, aggregate skills | CLI, report assembly | Replace | Stable metric IDs, computation and posting references |
| candidate_brief | Assembly and repair | Verify brief | Replace | Unpublished input |
| initial_verification | First audit | Diagnostics | Replace per generation | Initial claims, checks and issues |
| verification_result | Audit and repair | Router, CLI, exporter | Replace | Policy, claims, checks, issues, history, totals, digest and timing |
| publication_eligible | Terminal verification | CLI | Replace | False until approved |
| confidence_assessments, confidence_policy_version | Evaluate confidence | Uncertainty, outlook, validation | Replace | Stable metric keys, evidence IDs, counts, base and final strength |
| confidence_warnings | Evaluate confidence | Validation, CLI | Replace | Per-metric evidence mismatches also enter the deduplicated warnings channel |
| confidence_limitations | Build uncertainty | Validation | Replace | Prioritized limitations with counts and affected metrics |
| hiring_outlook | Determine outlook | Validation | Replace | One qualified label, indicators and missing comparisons |
| confidence_summary | Validate confidence | CLI, reporting | Replace | Validated assessments, outlook, major limitations and evidence IDs |
| report | Report nodes | Router, CLI | Replace | Context size, validated draft, errors, usage, corrections, fallback, status and export sizes |
| report_exports | Finalize verified brief | CLI | Replace | JSON and Markdown together or empty |
| final_brief | Finalize verified brief | CLI, exporter | Replace | Audited MarketBrief or null |
| assumptions | Coordinator | Enrich | Replace | Record explicit decisions |
| warnings | Any node | Monitor, enrich | Merge distinct text | Keep nonfatal issues across retries |
| errors | Coordinator | Monitor, router | Replace | Record sanitized failures |
| execution_events | Event coordinator | Monitor, SSE | Merge by ID and sequence | Replay public progress in order |
| provider_usage | Intake, planning, retrieval, skill scheduler, generate brief | Monitor | Replace map by call ID | Preserve measured usage without double counting |

## Checkpoints and interaction

Create a fresh run and thread by default. Pass the same thread_id as the checkpointer configurable thread_id on resume. Retrieve the saved state instead of calling create_initial_state again. Scope thread lookup to the authenticated owner. IDs separate histories but confer no authorization. Persist only validated data. Keep clients, configuration, secrets and callbacks in runtime dependencies. For strict LangGraph MessagePack decoding, allowlist the domain types in use. The checkpoint test demonstrates this for a populated subset. A production store and migration policy remain future work.

At a pause, save the assessment or plan and set the corresponding awaiting status. Send an InterruptPayload with matching run and thread IDs. Validate answers against that round's question IDs, accept free text and reassess. Require role, location and country before search. Validate a plan with SearchPlan.model_validate(data, context={"max_postings_per_run": settings.max_postings_per_run}) at planning and after edits. Recheck the approval and approved scope before searching. Preserve actual page inputs in attempts.

## Replay and provenance

- Return only worker deltas. Assign one stable batch ID per fixed partition of posting IDs. Replay replaces that ID. Recovery subsets receive child IDs and preserve the parent successes. Sort by ID for reproducible ordering. Schedule only one writer per batch in a step and discard stale results before merging. Start a new run if the sample changes after dispatch.
- Assign a unique sequence slot per logical event before dispatch. Reuse the ID and slot on replay. The first event wins on either collision. Repeated warning strings collapse. Rebuild history snapshots by round or attempt and replace posting lists so a replay cannot append a page twice.
- Map provider data into JobPosting with a stable provider-scoped ID and public permalink. Never copy request URLs or raw provider dictionaries. Supply clean public text, remove secrets from free text upstream and use trusted templates for event messages. Metadata permits only selected counters and a retry flag. Format an event with model_dump_json() for a future SSE data line.
- Retain missing or malformed salary inputs for review. Use explicit exclusions for unusable ranges. Percentages are on a 0–100 scale and null for empty denominators. Disclosure uses all eligible compensation postings, skills use eligible analysed postings, extraction coverage uses eligible extraction inputs and confidence uses the eligible sample.
- Generate BriefDraft using compact metric IDs. Enrich it with application-owned counts, confidence, notes and EvidenceRecord objects. Each insight cites evidence IDs and counts distinct supporting postings across its citations. Follow those IDs to field references, excerpts and public posting URLs. A salary band requires populated numeric compensation.salary.* evidence with matching currency/period units such as USD/annual. Omit it when unsupported.
- Structural checks do not establish factual accuracy. Verification recomputes claims from the retained sample, checks denominators, units, rounding, time windows and quotations, and blocks publication on unresolved critical issues.
