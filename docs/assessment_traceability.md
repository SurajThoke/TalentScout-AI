# Assessment traceability

Paths below are relative to backend/app and backend/tests unless marked otherwise. All rows describe implemented behavior. Offline means the cited local checks passed with synthetic inputs. Live status requires separate provider evidence. No confidential assessment material is included.

|Requirement|Implementation|Test|Scenario|Verification and limit|
|---|---|---|---|---|
|Compiled StateGraph and conditional routing|agent/graph.py, agent/routing.py|test_agent_graph.py, test_search_graph.py|E01–E10|Offline through AgentService|
|Typed state, reducers and checkpoint isolation|agent/state.py, services/agent.py|test_state.py, test_agent_graph.py|E02, E05, E31|Offline, in-memory checkpointer|
|Dynamic clarification, interrupt and Command resume|agent/nodes/intake.py, services/agent.py|test_agent_graph.py, test_api.py|E02–E05|Offline, scripted interpretations|
|Approval, edits, rejection and stale responses|agent/nodes/planning.py, services/run_manager.py|test_search_graph.py, test_api.py|E06–E08|Offline, same-thread validation|
|LLM-selected LangChain tools|agent/nodes/retrieval.py, tools/jobs_search.py|test_search_graph.py|E09–E11, E39|Offline binding, arguments and ToolMessage association. Gemini selection live-verified|
|Public job advertisements|providers/adzuna.py, services/normalization.py|test_providers.py|E09, E35–E39|Live Adzuna retrieval verified in small samples|
|Adaptive retries and filtering|services/deduplication.py, services/relevance.py, agent/nodes/preparation.py|test_preparation.py, test_search_graph.py|E09–E12, E42|Offline, one manually labeled sample|
|Demand and evidence|analytics/demand.py, analytics/evidence_builder.py|test_analytics.py|E13, E28|Offline sample counts and freshness only|
|Compensation|analytics/salary_normalization.py, analytics/compensation.py|test_analytics.py|E14–E17, E19, E44|Offline, no currency conversion|
|Skills and large batch processing|services/skill_extraction.py, analytics/batch_planner.py, analytics/skills.py|test_skills.py|E18, E20–E21, E43|Offline 250 postings, live CLI extraction on five ads after locality fix|
|Confidence and support counts|analytics/confidence.py, analytics/confidence_policy.py|test_confidence.py, test_confidence_scenarios.py|E22–E27, E40–E41|Offline policy grades|
|Hiring outlook|analytics/hiring_outlook.py|test_confidence_scenarios.py|E22–E28|Offline provisional Competitive fallback without supply|
|Structured Pydantic brief|schemas/market_brief.py, services/report_generation.py|test_reports.py|E28–E30|Offline deterministic assembly, live prose pending|
|JSON and Markdown|services/report_export.py, api/router.py|test_reports.py, test_api.py|E29–E30|Offline export parity and gates|
|Evidence verification and correction|verification/engine.py, agent/nodes/verification.py|test_verification.py, test_verification_scenarios.py|E28, E30|Offline selected mutations and bounded blocking|
|Failure recovery and budgets|providers/errors.py, providers/adzuna.py, agent/nodes/retrieval.py|test_providers.py, test_search_graph.py|E09–E11, E21, E30, E32–E38|Offline injected failures|
|Streaming, cancellation, capabilities|api/router.py, observability/broker.py, services/run_manager.py|test_api.py including test_live_stream|E29–E31|Offline replay plus loopback Uvicorn during execution|
|Browser, evidence explorer and audit|frontend/src, backend/scripts/offline_ui.py|frontend/tests/workspace.spec.ts, acceptance.spec.ts, states.spec.ts|E29–E31 plus Playwright|Local integration, some UI edge cases use intercepted responses|
|Continuous integration|.github/workflows/ci.yml|pytest and Playwright|All offline cases|Configured, hosted run pending|

The [generated results](../evaluations/reports/evaluation_results.json) identify the base revision and working tree status. No live result is inferred from an offline pass.
