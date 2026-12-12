"""Bounded audit, correction and terminal publication nodes."""
from functools import partial
from time import perf_counter

from langgraph.graph import END

from app.agent.nodes.intake import events
from app.schemas.evidence import Correction
from app.services import report_export, report_generation
from app.verification.canonical import rebuild
from app.verification.engine import verify


def verify_brief(state, cfg):
    start = perf_counter()
    old = state["verification_result"]
    history = old.history if old else []
    result = verify(state, state["candidate_brief"], cfg, history)
    entries = [("verification_started", f"Policy {result.policy_version}. 0 additional LLM calls."),
               ("claims_extracted", f"{result.inspected} claims.")]
    for kind, sections in [("numerical", {"demand", "skills", "compensation"}),
                           ("evidence", {"evidence", "excerpt"}),
                           ("recommendation", {"recommendations"})]:
        count = sum(c.section in sections for c in result.claims)
        entries.append((kind+"_verification_completed", f"{count} checks."))
    if result.critical_count:
        entries.extend([("unsupported_claim_detected", f"{result.failed} failed."),
                        ("critical_issue_detected", f"{result.critical_count} critical issues.")])
    if history:
        result.duration_seconds += old.duration_seconds
        entries.append(("reverification_completed", f"{len(result.history[-1].corrected_ids)} corrected."))
    entries.append(("verification_completed", f"{len(result.checks)} checks, {result.warning_count} warnings, "
                    f"{result.duration_seconds:.6f}s cumulative."))
    return dict(verification_result=result, initial_verification=state["initial_verification"] or result,
                execution_events=events(state, "verify_brief", *entries, started=start))


def route(state):
    result = state["verification_result"]
    if result.publication_eligible or len(result.history) >= 2:
        return "finalize_verified_brief"
    return "verification_fallback" if result.history else "correct_brief"


def correct_brief(state, cfg, fallback=False):
    start = perf_counter()
    old = state["verification_result"]
    strategy = "fallback" if fallback else "rebuild"
    change = Correction(strategy=strategy, affected_ids=old.invalid_claim_ids)
    result = old.model_copy(update={"history": [*old.history, change]})
    info = state["report"].copy()
    if fallback or any(k.startswith("narrative.") for k in old.invalid_claim_ids):
        info.update(draft=None, method="Deterministic fallback", fallback_reason="Verification safeguards")
    candidate = None
    try:
        canonical = rebuild(state, cfg)
        candidate = report_generation.assemble(dict(canonical, report=info), cfg)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, ArithmeticError):
        candidate = None  # Reverification of missing output fails closed.
    node = "verification_fallback" if fallback else "correct_brief"
    updates = {}
    if candidate and "research.normalized_salaries" in old.invalid_claim_ids:
        updates["normalized_salaries"] = canonical["normalized_salaries"]
    return dict(**updates, candidate_brief=candidate, report=info, verification_result=result,
                final_brief=None, publication_eligible=False, report_exports={},
                execution_events=events(state, node,
                    ("verification_fallback_activated" if fallback else "correction_started",
                     f"{strategy} for {old.failed} claims."),
                    ("correction_completed", "Awaiting audit." if candidate else "Rebuild failed."), started=start))


def finalize_verified_brief(state):
    result = state["verification_result"]
    brief, exports = None, {}
    entries = []
    if result.publication_eligible:
        brief = state["candidate_brief"].model_copy(deep=True)
        brief.verification = result
        brief.generation.verification = "verified"
        exports = report_export.render(brief)
        entries.append(("report_publication_approved", "Structured checks passed. See limitations."))
    else:
        entries.append(("report_publication_blocked", "Unresolved critical issues. See verification_result."))
    sizes = {k: len(v.encode()) for k, v in exports.items()}
    if sizes:
        entries.extend([("json_export_generated", f"{sizes['json']} bytes."),
                        ("markdown_export_generated", f"{sizes['md']} bytes.")])
    return dict(final_brief=brief, report_exports=exports, publication_eligible=result.publication_eligible,
                report=dict(state["report"], status="published" if brief else "blocked", export_bytes=sizes),
                execution_events=events(state, "finalize_verified_brief", *entries))


def attach(graph, previous, cfg):
    graph.add_node("verify_brief", partial(verify_brief, cfg=cfg))
    graph.add_edge(previous, "verify_brief")
    for name in ("correct_brief", "verification_fallback"):
        graph.add_node(name, partial(correct_brief, cfg=cfg, fallback=name == "verification_fallback"))
        graph.add_edge(name, "verify_brief")
    graph.add_node("finalize_verified_brief", finalize_verified_brief)
    graph.add_conditional_edges("verify_brief", route,
                                ["correct_brief", "verification_fallback", "finalize_verified_brief"])
    graph.add_edge("finalize_verified_brief", END)
