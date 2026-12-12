"""Conservative annual equivalents. No network, currency inference or FX."""

import math
import re

from app.analytics.statistics import ordered_unique
from app.schemas import NormalizedSalary, SalaryRecord


def origin(salary):
    if (salary.minimum is None and salary.maximum is None
            and not {"minimum", "maximum", "record"}.intersection(salary.malformed)
            and not salary.excerpt):
        return "missing"
    if salary.provider_estimate or salary.source == "provider-estimated":
        return "provider-estimated"
    if "provider_estimate" in salary.malformed:
        return "unknown"
    return salary.source.value


def normalize(posting, currency, cfg):
    salary = posting.salary or SalaryRecord()
    source = origin(salary)
    fields = dict(posting_id=posting.posting_id, original=salary, origin=source)

    def exclude(reason):
        return NormalizedSalary(**fields, exclusion_reason=reason)

    if source == "missing":
        return exclude("Missing salary")
    if salary.range_issue:
        return exclude(salary.range_issue)
    if not salary.minimum or not salary.maximum:
        return exclude("Nonpositive salary")
    if not salary.currency:
        return exclude("Unknown currency")
    if not currency or salary.currency != currency:
        return exclude("Incompatible or unspecified target currency")
    if not salary.period:
        return exclude("Unknown pay period")
    factors = {"annual": 1, "monthly": cfg.months_per_year, "weekly": cfg.weeks_per_year,
               "daily": cfg.days_per_year, "hourly": cfg.hours_per_year}
    factor = factors[salary.period]
    assumptions = []
    if salary.period != "annual":
        arrangement = " ".join([posting.employment_type or "", posting.contract_time or "", posting.title])
        if re.search(r"part[ _-]?time|contract|freelance|temporary|casual|fixed[ _-]?term", arrangement, re.I):
            return exclude("Schedule insufficient for annualization")
        assumptions.append(f"Assumed {factor} {salary.period} pay units per year.")
    low, high = salary.minimum * factor, salary.maximum * factor
    if not math.isfinite(high):
        return exclude("Annual value outside numeric limits")
    warnings = ["Wide advertised range"] if high / low >= cfg.salary_range_ratio else []
    return NormalizedSalary(**fields, minimum=low, maximum=high, midpoint=low/2 + high/2,
                            currency=salary.currency, period="annual",
                            conversion_assumptions=assumptions, diagnostics=warnings)


def normalize_all(postings, currency, cfg):
    return [normalize(p, currency, cfg) for p in ordered_unique(postings)]

