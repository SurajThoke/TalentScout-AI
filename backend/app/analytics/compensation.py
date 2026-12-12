"""Separate disclosed and estimated distributions across the complete sample."""

from bisect import bisect_right
from collections import Counter, defaultdict

from app.analytics.statistics import ordered_unique, percentage, percentile
from app.schemas import CompensationAnalysis
from app.schemas.analysis import EstimateSummary, SalaryBin

METHOD = ("One annual midpoint per compatible disclosed posting. Linear interpolation at "
          "(n - 1) times the quantile. No FX or trimming.")
SOURCES = ("employer-disclosed", "provider-estimated", "unknown", "missing")


def quartiles(values):
    return dict(percentile_25=percentile(values, .25), median=percentile(values, .5),
                percentile_75=percentile(values, .75))


def histogram(sample, values):
    if not values:
        return []
    low, high = values[0], values[-1]
    bins = min(10, len(values)) if low != high else 1
    cuts = sorted({low + (high-low) * (i/bins) for i in range(1, bins)} - {low, high})
    edges = [low, *cuts, high]
    groups = [[] for _ in edges[1:]]
    for row in sample:
        groups[bisect_right(cuts, row.midpoint)].append(row.posting_id)
    return [SalaryBin(lower=edges[i], upper=edges[i+1], upper_inclusive=i == len(groups)-1,
                      count=len(ids), supporting_posting_ids=ids) for i, ids in enumerate(groups)]


def analyze(records, currency, cfg):
    rows = ordered_unique(records)
    n = len(rows)
    sources = Counter(r.origin for r in rows)
    disclosed, estimates, excluded = [], [], []
    flags = defaultdict(list)
    for row in rows:
        for flag in row.diagnostics:
            flags[flag].append(row.posting_id)
        reason = row.exclusion_reason
        if not reason and (row.currency != currency or row.period != "annual"):
            reason = "Incompatible units"
        if not reason and row.origin == "employer-disclosed":
            disclosed.append(row)
            continue
        if not reason and row.origin == "provider-estimated":
            estimates.append(row)
            reason = "Provider estimate only"
        excluded.append(row.model_copy(update={"exclusion_reason": reason or "Unverified origin"}))

    values = sorted(r.midpoint for r in disclosed)
    stats = quartiles(values)
    low, high = stats["percentile_25"], stats["percentile_75"]
    if len(values) >= cfg.salary_iqr_min_sample:
        margin = cfg.salary_iqr_multiplier * (high - low)
        for row in disclosed:
            if row.midpoint < low - margin or row.midpoint > high + margin:
                flags["Outside IQR fences"].append(row.posting_id)
    limitations = ["Disclosure may be selective. This sample may not represent the market."]
    if not values:
        limitations.append(f"No usable employer-disclosed annual salary in {currency or 'a selected currency'}.")
    elif len(values) < cfg.salary_iqr_min_sample:
        limitations.append("Small disclosed sample. Quartiles may be unstable.")
    estimated = EstimateSummary(
        sample_count=len(estimates), supporting_posting_ids=[r.posting_id for r in estimates],
        currency=currency if estimates else None, period="annual" if estimates else None,
        limitation="Provider predictions only. These are not employer offers.",
        **quartiles(sorted(r.midpoint for r in estimates)))
    return CompensationAnalysis(
        total_eligible=n, salary_available=n-sources["missing"], missing_salary=sources["missing"],
        employer_disclosed=sources["employer-disclosed"], provider_estimated=sources["provider-estimated"],
        unknown_source=sources["unknown"], usable_normalized=len(values),
        availability_percentage=percentage(n-sources["missing"], n),
        disclosure_percentage=percentage(sources["employer-disclosed"], n),
        estimated_percentage=percentage(sources["provider-estimated"], n),
        usable_percentage=percentage(len(values), n),
        minimum=values[0] if values else None, maximum=values[-1] if values else None,
        histogram=histogram(disclosed, values),
        middle_50=(low, high) if values else None, currency=currency if values else None,
        period="annual" if values else None, estimates=estimated, excluded_records=excluded,
        source_distribution={key: sources[key] for key in SOURCES},
        exclusion_counts=Counter(r.exclusion_reason for r in excluded), diagnostics=flags,
        supporting_posting_ids=[r.posting_id for r in disclosed], methodology=METHOD,
        limitations=limitations, **stats)

