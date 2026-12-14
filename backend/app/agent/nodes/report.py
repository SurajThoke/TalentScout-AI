"""Phase 10 replacement channels. Only validated narrative enters checkpoints."""
from functools import partial
from time import perf_counter

from pydantic import ValidationError

from app.agent.nodes import verification
from app.agent.nodes.intake import events
from app.agent.report_prompt import INSTRUCTIONS
from app.providers import llm
from app.providers.errors import ProviderError, ProviderResponseError
from app.schemas import BriefDraft, ProviderUsage
from app.services import report_context, report_generation


def prepare_report(state, cfg):
    start = perf_counter()
    size = len(report_context.encode(report_context.build(state, cfg)).encode())
    reason = None
    if not cfg.report_llm:
        reason = "Report synthesis disabled"
    elif not cfg.report_call_budget or size > cfg.report_context_bytes:
        reason = "Report budget exhausted"
    elif not state["demand_analysis"].total_relevant_unique:
        reason = "No relevant postings"
    info = dict(context_bytes=size, calls=0, corrections=0, usage=[], errors=[], draft=None, fallback_reason=reason)
    return dict(report=info, final_brief=None, candidate_brief=None, report_exports={},
                publication_eligible=False, verification_result=None, initial_verification=None,
                execution_events=events(state, "prepare_report",
        ("report_context_prepared", f"Public context {size} bytes."),
        ("report_generation_started", "Preparing customer brief."), started=start))


def generate_brief(state, cfg):
    start = perf_counter()
    info = state["report"].copy()
    entries = []
    context = report_context.build(state, cfg)
    prompt = INSTRUCTIONS
    if info["errors"]:
        prompt += ("\nPrevious draft rejected. Validation error: " + info["errors"][-1]
                   + "\nReturn the corrected full draft. Python supplies all summary facts. "
                     "Provide only a plain sentence in summary_caveat.")
        entries.append(("report_correction_started", "One correction permitted."))
    tokens = None
    try:
        model = llm.create_model(cfg.model_copy(update={"llm_max_retries": 0}))
        chain = model.with_structured_output(BriefDraft, method="json_schema", include_raw=True)
        info["corrections"] = info["calls"]
        info["calls"] += 1
        raw, tokens = llm.invoke(cfg, chain, prompt + "\nDATA\n" + report_context.encode(context))
        entries.append(("structured_narrative_received", "Structured response received."))
        draft = report_generation.validate(raw, context)
        report_generation.executive(state, draft)
        info["draft"] = report_context.public(draft.model_dump(mode="json"), cfg)
    except ProviderResponseError as exc:
        tokens = getattr(exc, "tokens", None)
        info["errors"] = info["errors"] + ["Malformed response. Return a complete structured draft."]
    except (ProviderError, TimeoutError) as exc:
        info["fallback_reason"] = getattr(exc, "category", "timeout")
    except ValidationError as exc:
        fields = [str(e["loc"][0]) for e in exc.errors() if e["loc"] and e["loc"][0] in BriefDraft.model_fields]
        info["errors"] = info["errors"] + ["Invalid draft fields: " + (", ".join(fields[:5]) or "summary or schema")]
    except ValueError as exc:
        # Never expose provider text from a client/schema configuration failure.
        if entries and entries[-1][0] == "structured_narrative_received":
            info["errors"] = info["errors"] + [str(exc)[:240]]
        else:
            info["fallback_reason"] = "Structured output unavailable"
    except (TypeError, NotImplementedError):
        info["fallback_reason"] = "Structured output unavailable"
    if info["calls"] > len(info["usage"]):
        usage = ProviderUsage(provider=cfg.llm_provider, model_name=cfg.llm_model, api_requests=1,
                              duration_seconds=perf_counter()-start, **{k: v for k, v in (tokens or {}).items()
                              if k in ("input_tokens", "output_tokens", "total_tokens") and type(v) is int and v >= 0})
        info["usage"] = info["usage"] + [usage.model_dump(mode="json")]
    ledger = dict(state["provider_usage"])
    for number, row in enumerate(info["usage"], 1):
        ledger[f"report.{number}"] = ProviderUsage.model_validate(row)
    return dict(report=info, provider_usage=ledger,
                execution_events=events(state, "generate_brief", *entries, started=start))


def validate_brief(state, cfg):
    start = perf_counter()
    info = state["report"].copy()
    if info["draft"]:
        report_generation.validate(info["draft"], report_context.build(state, cfg))
        info["method"] = "LLM-assisted"
        entry = ("narrative_validation_completed", "Sections and references validated.")
    else:
        if info["calls"] >= cfg.report_call_budget and not info["fallback_reason"]:
            info["fallback_reason"] = "Invalid draft. Correction budget exhausted."
        entry = ("narrative_validation_failed", info["errors"][-1] if info["errors"] else info["fallback_reason"])
    return dict(report=info, execution_events=events(state, "validate_brief", entry, started=start))


def fallback(state):
    start = perf_counter()
    info = dict(state["report"], method="Deterministic fallback", draft=None)
    return dict(report=info, execution_events=events(state, "fallback",
                ("deterministic_fallback_activated", info["fallback_reason"]), started=start))


def finalize_brief(state, cfg):
    start = perf_counter()
    try:
        brief = report_generation.assemble(state, cfg)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, ArithmeticError):
        # A malformed ledger can fail assembly before a candidate exists.
        # Do not log raw validation errors or bypass the bounded recovery path.
        return dict(candidate_brief=None, report=dict(state["report"], status="assembly_failed"),
                    execution_events=events(state, "finalize_brief",
                        ("report_generation_completed", "Assembly failed. Routing to verification."), started=start))
    g = brief.generation
    return dict(candidate_brief=brief, final_brief=None, report=dict(state["report"], status="brief_generated"),
                report_exports={}, verification_result=None, initial_verification=None, publication_eligible=False,
                execution_events=events(state, "finalize_brief",
                    ("market_brief_assembled", f"{len(brief.evidence)} evidence records."),
                    ("report_generation_completed", f"{g.method}. {g.calls} calls, {g.corrections} corrections, "
                     f"{len(g.errors)} validation errors. Verification pending."), started=start))


def attach(graph, previous, cfg):
    for node in (prepare_report, generate_brief, validate_brief, finalize_brief):
        graph.add_node(node.__name__, partial(node, cfg=cfg))
    graph.add_node("fallback", fallback)
    graph.add_edge(previous, "prepare_report")
    graph.add_conditional_edges("prepare_report", lambda s: "fallback" if s["report"]["fallback_reason"]
                                else "generate_brief", ["fallback", "generate_brief"])
    graph.add_edge("generate_brief", "validate_brief")
    graph.add_conditional_edges("validate_brief", lambda s: "finalize_brief" if s["report"]["draft"] else
                                "fallback" if s["report"]["fallback_reason"] else "generate_brief",
                                ["finalize_brief", "fallback", "generate_brief"])
    graph.add_edge("fallback", "finalize_brief")
    verification.attach(graph, "finalize_brief", cfg)
