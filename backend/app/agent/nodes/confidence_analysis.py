"""Replacement channels for report inputs. No provider or report generation."""
from functools import partial
from time import perf_counter

from langgraph.graph import END

from app.agent.nodes.intake import events
from app.analytics import hiring_outlook, uncertainty
from app.analytics.confidence import Evaluation
from app.schemas.confidence import ConfidenceSummary


def evaluate_confidence(state, cfg):
    start = perf_counter()
    version = cfg.confidence_policy.version
    entries = [("confidence_assessment_started", f"Policy {version}. Zero additional LLM calls.")]
    evaluation = Evaluation(state, cfg.confidence_policy)
    evaluation.evaluate_demand()
    evaluation.evaluate_compensation(cfg)
    evaluation.evaluate_skills()
    metrics = evaluation.results
    for name, key in (("demand", "demand.total_relevant_unique"), ("compensation", "compensation.salary"),
                      ("skill", "skills.dataset_coverage")):
        item = metrics[key]
        entries.append((name + "_confidence_evaluated",
                        f"{key} {item.level}, {item.supporting_sample_size}/{item.eligible_sample_size}."))
    for key, item in metrics.items():
        if item.level != item.base_level:
            entries.append(("confidence_downgrade_applied",
                            f"{key} {item.base_level} to {item.level}. {' '.join(item.downgrade_reasons)}"[:500]))
    warnings = sorted({w for item in metrics.values() for w in item.validation_warnings})
    return dict(confidence_assessments=metrics, confidence_policy_version=version,
                confidence_warnings=warnings, warnings=warnings,
                execution_events=events(state, "evaluate_confidence", *entries, started=start))


def build_uncertainty(state, cfg):
    start = perf_counter()
    issues = uncertainty.build(state, cfg.confidence_policy)
    entries = [("evidence_limitation_identified", issue.description[:500]) for issue in issues]
    return dict(confidence_limitations=issues,
                execution_events=events(state, "build_uncertainty", *entries, started=start))


def determine_outlook(state):
    start = perf_counter()
    result = hiring_outlook.determine(state)
    return dict(hiring_outlook=result, execution_events=events(
        state, "determine_outlook", ("hiring_outlook_evaluated", result.reason),
        ("provisional_outlook_fallback_applied", f"{result.level}, {result.confidence} confidence."),
        started=start))


def validate_confidence(state):
    start = perf_counter()
    metrics = state["confidence_assessments"]
    summary = ConfidenceSummary(
        assessments=metrics, policy_version=state["confidence_policy_version"], outlook=state["hiring_outlook"],
        major_limitations=[i for i in state["confidence_limitations"] if i.severity == "major"],
        evidence_ids=sorted({ref for item in metrics.values() for ref in item.evidence_ids}))
    return dict(confidence_summary=summary, execution_events=events(
        state, "validate_confidence", ("confidence_analysis_completed",
        f"Policy {summary.policy_version}, {len(metrics)} assessments, {len(state['confidence_warnings'])} "
        "warnings, 0 additional LLM calls. Report inputs ready."), started=start))


def attach(graph, previous, settings):
    for node in (evaluate_confidence, build_uncertainty, determine_outlook, validate_confidence):
        action = partial(node, cfg=settings) if node in (evaluate_confidence, build_uncertainty) else node
        graph.add_node(node.__name__, action)
        graph.add_edge(previous, node.__name__)
        previous = node.__name__
    if settings.reports_enabled:
        from app.agent.nodes import report
        report.attach(graph, previous, settings)
    else:
        graph.add_edge(previous, END)
