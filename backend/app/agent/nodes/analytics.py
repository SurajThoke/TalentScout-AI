"""Sequential local calculations. Preserve the retrieval status and provider ledger."""

from time import perf_counter

from app.agent.nodes.intake import events
from app.analytics import compensation, demand, evidence_builder, salary_normalization


def analyze_demand(state, cfg):
    start = perf_counter()
    dataset = state["dataset"]
    reference = state["analysis_reference"] or state["execution_events"][-1].timestamp
    windows = [p.max_age_days for a in dataset.attempts for call in a.calls
               for p in call.parameters if p.max_age_days]
    result = demand.analyze(dataset.postings, state["search_plan"], reference, windows)
    return dict(demand_analysis=result, analysis_reference=reference, execution_events=events(
        state, "analyze_demand", ("demand_started", "Counting retained postings."),
        ("demand_completed", f"{result.total_relevant_unique} postings, {result.unique_employers} employers."),
        started=start))


def normalize_salaries(state, cfg):
    start = perf_counter()
    warnings = []
    try:
        rows = salary_normalization.normalize_all(
            state["dataset"].postings, state["search_plan"].preferred_currency, cfg)
    except (ValueError, TypeError, ArithmeticError):
        rows = []
        warnings.append("Salary normalization unavailable. Demand results retained.")
    return dict(normalized_salaries=rows, warnings=warnings, execution_events=events(
        state, "normalize_salaries", ("salary_normalization_started", "Checking units and salary ranges."),
        ("salary_normalization_completed", f"Reviewed {len(rows)} records, "
         f"{sum(r.midpoint is not None for r in rows)} compatible annual equivalents."), started=start))


def analyze_compensation(state, cfg):
    start = perf_counter()
    entries = [("compensation_started", "Calculating separate salary distributions.")]
    result = None
    try:
        rows = state["normalized_salaries"]
        if len(rows) != len(state["dataset"].postings):
            raise ValueError("Incomplete salary normalization")
        result = compensation.analyze(rows, state["search_plan"].preferred_currency, cfg)
        warnings = result.limitations
        entries.append(("salary_exclusion_summary", f"Excluded from primary sample {result.exclusion_counts}."[:500]))
        message = f"{result.usable_normalized}/{result.total_eligible} usable disclosed salaries."
    except (ValueError, TypeError, ArithmeticError):
        message = "Compensation unavailable. Demand results retained."
        warnings = [message]
    entries.extend(("salary_coverage_warning", w) for w in warnings)
    entries.append(("compensation_completed", message))
    return dict(compensation_analysis=result, warnings=warnings,
                execution_events=events(state, "analyze_compensation", *entries, started=start))


def build_evidence(state, cfg):
    start = perf_counter()
    records = evidence_builder.build(state["dataset"].postings, state["demand_analysis"],
                                     state["normalized_salaries"], state["compensation_analysis"])
    status = "analytics_ready" if state["compensation_analysis"] else "partial"
    return dict(evidence_records=records, analytics_status=status, execution_events=events(
        state, "build_evidence", ("evidence_generated", f"Generated {len(records)} metric records."),
        ("analytics_completed", f"{status}. No additional LLM calls."), started=start))

