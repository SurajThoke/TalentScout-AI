# Initial collection with Gemini and Adzuna

Run the [interactive CLI](../README.md#interactive-search) from the backend environment.
The [graph diagram and state owners](state_design.md) describe the checkpoint boundaries.

## Plan and review

Finalization supplies a ResearchReadyRequest. Gemini returns a compact structured
proposal containing the exact primary title, optional synonyms and a short strategy.
The planner constructs SearchPlan by copying geography, seniority, work mode,
industry, additional requirements and preferred currency from the validated request.
A missing currency defaults by country during finalization. It never supplies a
currency for salary evidence. Age and counts come from settings. The effective
target is capped at the run maximum and the relevance goal at the effective target.
These defaults appear in assumptions. The final plan reflects any approved edits.

Validation rejects unknown markets outside the application's conservative country
allowlist, conflicting known places, unsafe labels, duplicates and changes of
discipline. Variant validation accepts reordered words and a limited software title
synonym set. This can exclude useful variants. One format correction is allowed.
An invalid proposal or planning provider error falls back to the validated title
alone, with a warning, event and plan_fallback flag. Unsafe scope stops the run.
Fallback never triggers a direct search.

Plan generation commits before the approval node calls interrupt. Reviewers can
edit target_postings, min_relevant_postings and max_age_days within the displayed
limits. Start a fresh request to change the role or market. The service validates
before dispatching Command(resume=...) on the same thread. The node checks the
decision again on replay. An invalid edit leaves the pause intact. Cancel ends
without a tool call. REQUIRE_PLAN_APPROVAL=false skips this gate only.

```python
# After resolving any clarification on this service instance
pause = service.pending(thread)
if pause and pause["interrupt_type"] == "plan_approval":
    edited = {**pause["payload"], "target_postings": 10, "min_relevant_postings": 5}
    state = service.resume(thread, {"approved": True, "edited_plan": edited})
    # For unchanged approval omit edited_plan. To cancel pass {"approved": False}.
```

## Model and tool boundary

Each selection round binds the actual search_jobs StructuredTool with bind_tools.
Gemini sees the approved parameters, allowable next pages, remaining budgets,
sample count and compact history. The graph reads AIMessage.tool_calls and
validates name, unique ID, strict SearchArgs, exact scope, next page and capacity.
A missing valid call before retrieval permits one corrective prompt within budget.
Repeated failure ends explicitly. No graph node synthesizes tool calls.

Execution passes each validated LangChain call to the tool. The content_and_artifact
contract produces a ToolMessage with the original tool_call_id. Content contains
counts, duration, pagination and safe outcomes. The artifact carries normalized
JobPosting objects. Only selected summary fields and newly retained counts are
copied into the next independent prompt. Neither full messages nor descriptions,
provider text, source links or artifacts are replayed to Gemini. Raw postings live
in the thread's state. No shared mutable evidence store is used.

The tool delegates to [Adzuna search](https://developer.adzuna.com/docs/search)
through AdzunaClient. Country and page select the endpoint. The client sends what,
where, results_per_page and max_days_old. Seniority, work mode, skills and industry
remain requirements for later relevance checks. The application does not enforce
them as native provider filters.

## Limits and observations

- Defaults are 100 unique postings, 50 desired relevant postings, a hard cap of
  300 distinct posting IDs and a configurable age window. Check backend/.env overrides.
- Use a constant page size of min(25 by default, target), at most 50. Each title
  starts at page one. A short or empty page or reached query total closes that
  title. Recheck queued pages after every response. Multiple calls run sequentially.
- Defaults permit eight initial calls, sixteen total, four selection rounds and 24 HTTP
  requests. Only the provider retries transient failures. Remaining HTTP capacity
  caps each page's retries. Gemini graph calls disable SDK retries. Configuration
  limits are application controls and do not describe provider quotas.
- SearchAttempt stores each page's parameters, duration including retries and
  normalization, query total, returned and normalized counts, duplicates, retained
  count and warnings. An oversized response fails. A final page may contain more
  rows than fit the target. The graph saves only the remaining sample capacity.
  Count actual Adzuna requests by summing api_requests across attempts. Count
  Gemini invocations using provider_usage. Each query total stays independent.
- Evaluate each batch for [adaptive retrieval](adaptive_search_and_data_quality.md). Empty results are
  successful. A failure after a successful page preserves evidence and produces
  retrieval_complete with warnings. A failure before any success produces failed.
  Authentication, configuration, quota, timeout, unavailability and malformed
  responses use safe categories. No authenticated request URLs enter telemetry.

## Evidence and limitations

The posting ID is an Adzuna prefix and SHA-256 of a tagged provider ID. Without
an ID the hash uses a distinct tag and JSON array of country, public URL, title,
company, place, publication timestamp and description. Content changes can change
the fallback ID. Exact IDs retain the first observation. Invalid titles are skipped.
Missing fields stay null. Only recognized vacancy query parameters survive and
credentialed links excluded. A stripped link may no longer work. Retrieval time
uses UTC and publication dates require a timezone. Treat descriptions as untrusted.

SalaryRecord isolates malformed scalars. A positive prediction flag marks a
provider estimate. A negative flag alone cannot prove employer disclosure.
Currency and period remain unknown without reliable evidence. Results are an
observed sample with no coverage guarantee. Phase 6 reevaluates all admitted
observations, including repeated IDs. Analytics and reports remain future work.
