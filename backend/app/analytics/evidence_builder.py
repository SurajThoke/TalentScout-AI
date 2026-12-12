"""Build a replacement ledger of scalar metrics for one canonical sample."""

from hashlib import sha256
import json

from app.analytics.statistics import ordered_unique
from app.schemas import EvidenceRecord
from app.schemas.evidence import EvidenceReference


def build(postings, demand, salaries, compensation):
    index = {p.posting_id: p for p in ordered_unique(postings)}
    if set(demand.supporting_posting_ids) != set(index):
        raise ValueError("Demand population differs from evidence")
    records = {}

    def emit(metric, ids, method, value=None, unit="postings", limitations=()):
        ids = sorted(ids)
        if metric in records or not set(ids) <= index.keys():
            raise ValueError("Duplicate metric or unknown supporting posting")
        refs = [EvidenceReference(posting_id=k, provider=index[k].provider, source_url=index[k].source_url)
                for k in ids if index[k].source_url]
        notes = list(limitations)
        if len(refs) < len(ids):
            notes.append(f"{len(ids)-len(refs)} supporting postings lack a public source link.")
        if unit == "postings" and value is None:
            value = len(ids)
        payload = json.dumps([metric, ids, value, unit, len(index)], ensure_ascii=True)
        records[metric] = EvidenceRecord(
            evidence_id="metric:" + sha256(payload.encode()).hexdigest(), metric_id=metric,
            computed_value=value, unit=unit, supporting_posting_ids=ids, supporting_count=len(ids),
            eligible_count=len(index), methodology=method + " Population: all relevant unique postings.",
            references=refs, limitations=notes)

    emit("demand.total_relevant_unique", index, "Count canonical IDs.", limitations=demand.limitations)
    emit("demand.older_than_30_days", demand.metric_support["freshness.over_30"],
         "Publication more than 30 days before the UTC reference.")
    emit("demand.missing_date_count", demand.metric_support["freshness.unknown"],
         "Missing, invalid or future publication.")
    known = demand.metric_support["known_employer_count"]
    emit("demand.unique_employers", known, "Distinct normalized names among identified employers.",
         demand.unique_employers, "employers")
    for name, ids in sorted(demand.metric_support.items()):
        method = "Count records in observed category."
        if name.startswith(("freshness.", "last_", "date.")):
            method = f"Publication in UTC relative to {demand.reference_time.isoformat()}, inclusive upper bounds."
        emit("demand." + name, ids, method)
    for group in demand.employers + demand.titles:
        kind = "employer" if group.category == "employer" else "title"
        prefix = f"demand.{kind}.{group.canonical}"
        emit(prefix + ".count", group.supporting_posting_ids, "Count by canonical group.")
        emit(prefix + ".percentage", group.supporting_posting_ids,
             "Group count divided by population times 100.", group.percentage, "%")

    if compensation is None:
        return list(records.values())
    rows = ordered_unique(salaries)
    if {r.posting_id for r in rows} != set(index):
        raise ValueError("Salary population differs from evidence")
    c = compensation
    for name, origin, rate in (
        ("salary_available", None, "availability_percentage"),
        ("employer_disclosed", "employer-disclosed", "disclosure_percentage"),
        ("provider_estimated", "provider-estimated", "estimated_percentage"),
        ("unknown_source", "unknown", None), ("missing_salary", "missing", None)
    ):
        ids = [r.posting_id for r in rows if (r.origin == origin if origin else r.origin != "missing")]
        emit("salary." + name, ids, "Count by recorded salary origin.")
        if rate:
            emit("salary." + rate, ids, f"{name} divided by population times 100.", getattr(c, rate), "%")
    emit("salary.usable_percentage", c.supporting_posting_ids,
         "Usable disclosed records divided by population times 100.", c.usable_percentage, "%")
    for i, bucket in enumerate(c.histogram):
        end = "]" if bucket.upper_inclusive else ")"
        emit(f"salary.histogram.{i}", bucket.supporting_posting_ids,
             f"Disclosed annual midpoints in [{bucket.lower}, {bucket.upper}{end} {c.currency}.")
    for reason in sorted(c.exclusion_counts):
        ids = [r.posting_id for r in c.excluded_records if r.exclusion_reason == reason]
        emit("salary.excluded." + reason, ids, "Primary sample exclusion reason.")
    for name, ids in sorted(c.diagnostics.items()):
        emit("salary.flag." + name, ids, "Diagnostic only. Unusual values retained.")
    for estimated, summary in ((False, c), (True, c.estimates)):
        prefix = "compensation.estimate." if estimated else "compensation.salary."
        ids = summary.supporting_posting_ids
        method = c.methodology.replace("disclosed", "estimated") if estimated else c.methodology
        notes = [summary.limitation] if estimated else c.limitations
        emit(prefix + ("sample_count" if estimated else "usable_normalized"), ids, method)
        fields = ["percentile_25", "median", "percentile_75"]
        if not estimated:
            fields.extend(["minimum", "maximum"])
        for field in fields:
            emit(prefix + field, ids, method, getattr(summary, field),
                 f"{summary.currency}/annual" if summary.currency else "N/A", notes)
    return list(records.values())

