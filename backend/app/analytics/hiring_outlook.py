"""Demand-only policy. There is no comparable candidate supply series."""
from app.schemas.common import ConfidenceLevel, HiringOutlook
from app.schemas.confidence import QualifiedOutlook


def determine(state):
    indicators, refs = {}, []
    d = state["demand_analysis"]
    for key, field in (("total_relevant_unique", "total_relevant_unique"),
                       ("unique_employers", "unique_employers"), ("freshness", "last_7_days")):
        item = state["confidence_assessments"]["demand." + key]
        if item.available and not item.validation_warnings:
            indicators[field] = getattr(d, field)
            refs.extend(item.evidence_ids)
            if key == "freshness":
                indicators["dated_postings"] = item.supporting_sample_size
    n = indicators.get("total_relevant_unique")
    reason = (f"{n} observed postings describe employer demand only." if n else
              "Insufficient evidence to assess hiring conditions.")
    return QualifiedOutlook(
        level=HiringOutlook.COMPETITIVE, confidence=ConfidenceLevel.LOW,
        reason=reason + " Without comparable candidate supply, hiring difficulty is unknown.",
        evidence_ids=sorted(set(refs)), observed_indicators=indicators,
        missing_indicators=["Available qualified candidates", "Applicants per posting"],
        rules=["Use the neutral fallback without matched supply and a comparable benchmark."],
        limitations=["Advertisements cannot establish actual hiring difficulty or predict outcomes."],
        provisional=True, policy_version=state["confidence_policy_version"])
