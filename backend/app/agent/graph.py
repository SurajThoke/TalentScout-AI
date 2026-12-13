"""Checkpoint plans before review and attempts before continuation."""

from functools import partial
from time import perf_counter

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START
from app.observability.runtime import ObservedGraph
from langgraph.types import interrupt

from app.agent.nodes import analytics, confidence_analysis, planning, preparation, retrieval, skill_analysis
from app.agent.nodes.intake import evaluate, events
from app.agent.policy import CURRENCIES
from app.agent.routing import route
from app.agent.state import AgentState
from app.config import Settings
from app.schemas import ClarificationExchange, InterruptPayload, ResearchReadyRequest
from app.schemas.common import RunStatus


def begin(state: AgentState) -> dict:
    return dict(status=RunStatus.RUNNING, execution_events=events(
        state, "intake", ("run_started", "Run started."), ("node_started", "Intake started.")))


def prepare(state: AgentState) -> dict:
    return dict(status=RunStatus.AWAITING_CLARIFICATION,
                clarification_round=state["clarification_round"] + 1,
                execution_events=events(state, "prepare",
                    ("clarification_requested", "Questions ready."),
                    ("run_paused", "Waiting for clarification.")))


def exchange_for(state: AgentState, answers: list[dict]) -> ClarificationExchange:
    """Use the resolved invariant to check completeness before committing a resume."""
    return ClarificationExchange(questions=state["clarification_assessment"].questions,
                                 answers=answers, round_number=state["clarification_round"],
                                 resolved=True).model_copy(update={"resolved": False})


def clarify(state: AgentState) -> dict:
    payload = InterruptPayload(
        run_id=state["run_id"], thread_id=state["thread_id"], interrupt_type="clarification",
        clarification_round=state["clarification_round"], hiring_request=state["hiring_request"],
        payload=state["clarification_assessment"],
    )
    answers = interrupt(payload.model_dump(mode="json"))
    return dict(status=RunStatus.RUNNING,
                clarification_history=[*state["clarification_history"], exchange_for(state, answers)],
                execution_events=events(state, "clarify", ("clarification_received", "Answers received.")))


def finalize(state: AgentState) -> dict:
    started = perf_counter()
    request = state["hiring_request"].research_ready()
    assumptions = list(state["assumptions"])
    if not request.preferred_currency:
        currency = CURRENCIES[request.country_code]
        request = ResearchReadyRequest(**{**request.model_dump(), "preferred_currency": currency})
        assumptions.append(f"Defaulted currency to {currency} for {request.country_code}.")
    return dict(status=RunStatus.READY_FOR_SEARCH, hiring_request=request, assumptions=assumptions,
                execution_events=events(state, "finalize",
                    ("request_finalized", "Hiring request validated."),
                    ("phase_completed", "Ready for search planning."), started=started))


def unresolved(state: AgentState) -> dict:
    message = "Clarification limit reached. Start again with a specific job title, region and country."
    return dict(status=RunStatus.UNRESOLVED, warnings=[message],
                execution_events=events(state, "unresolved", ("run_failed", message)))


def build_graph(settings: Settings, saver: InMemorySaver, *, intake_only=False, stop_on_failure=False):
    graph = ObservedGraph(AgentState)
    graph.add_node("begin", begin)
    graph.add_edge(START, "begin")
    graph.add_edge("begin", "intake")
    for name in ("intake", "reassess"):
        graph.add_node(name, partial(evaluate, settings=settings))
        graph.add_conditional_edges(name, partial(route, limit=settings.max_clarification_rounds),
                                    ["prepare", "finalize", "unresolved", END])
    graph.add_node("prepare", prepare)
    graph.add_node("clarify", clarify)
    graph.add_edge("prepare", "clarify")
    graph.add_edge("clarify", "reassess")
    graph.add_node("finalize", finalize)
    graph.add_node("unresolved", unresolved)
    if intake_only:
        graph.add_edge("finalize", END)
    else:
        graph.add_edge("finalize", "plan")
        graph.add_node("plan", partial(planning.plan_search, cfg=settings))
        graph.add_node("approve", partial(planning.approve, cfg=settings))
        graph.add_conditional_edges("plan", lambda s: {
            RunStatus.FAILED: END, RunStatus.AWAITING_PLAN_APPROVAL: "approve",
            RunStatus.RUNNING: "select",
        }[s["status"]], ["approve", "select", END])
        graph.add_conditional_edges("approve", lambda s: END if s["status"] == RunStatus.CANCELLED
                                    else "select", ["select", END])
        for name, node in (("select", retrieval.select), ("execute", retrieval.execute)):
            graph.add_node(name, partial(node, cfg=settings))
            graph.add_conditional_edges(name, partial(retrieval.route_retrieval, cfg=settings),
                                        ["select", "execute", "finish"])
        graph.add_node("finish", partial(retrieval.finish, cfg=settings))
        for node in (preparation.deduplicate, preparation.evaluate_relevance, preparation.assess_quality,
                     preparation.assess_sufficiency, preparation.adapt, preparation.finalize_evidence):
            graph.add_node(node.__name__, partial(node, cfg=settings))
        if stop_on_failure:
            graph.add_conditional_edges("finish", lambda s: END if s["status"] == RunStatus.FAILED
                                        else "deduplicate", [END, "deduplicate"])
        else:
            graph.add_edge("finish", "deduplicate")
        graph.add_edge("deduplicate", "evaluate_relevance")
        graph.add_edge("evaluate_relevance", "assess_quality")
        graph.add_edge("assess_quality", "assess_sufficiency")
        graph.add_conditional_edges("assess_sufficiency", preparation.route_evidence,
                                    ["adapt", "finalize_evidence"])
        graph.add_conditional_edges("adapt", lambda s: "select" if s["strategy"] else "finalize_evidence",
                                    ["select", "finalize_evidence"])
        previous = "finalize_evidence"
        for node in (analytics.analyze_demand, analytics.normalize_salaries,
                     analytics.analyze_compensation, analytics.build_evidence):
            graph.add_node(node.__name__, partial(node, cfg=settings))
            graph.add_edge(previous, node.__name__)
            previous = node.__name__
        if settings.skills_enabled:
            skill_analysis.attach(graph, previous, settings)
            previous = "aggregate_skills"
        confidence_analysis.attach(graph, previous, settings)
    graph.add_edge("unresolved", END)
    return graph.compile(checkpointer=saver)
