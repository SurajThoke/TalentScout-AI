"""Consolidate shared concerns without repeated penalties."""
from hashlib import sha256

from app.schemas.confidence import Limitation


def build(state, policy):
    issues = {}
    metrics = state["confidence_assessments"]
    n = len(state["dataset"].postings)

    def add(category, description, keys, counts, severity="major"):
        lid = category + ":" + sha256(description.encode()).hexdigest()[:16]
        if lid not in issues:
            issues[lid] = Limitation(limitation_id=lid, category=category, severity=severity,
                                     description=description, dimensions=[], counts=counts, evidence_ids=[])
        issue = issues[lid]
        issue.dimensions = sorted(set(issue.dimensions).union(keys))
        issue.evidence_ids = sorted(set(issue.evidence_ids).union(
            *(metrics[k].evidence_ids for k in keys if k in metrics)))

    add("supply", "Candidate supply and a comparable hiring benchmark are unavailable.",
        ["hiring_outlook"], {"postings": n})
    parents = [k for k in metrics if not k.startswith("skills.") or k == "skills.dataset_coverage"]
    add("provider", "Collected advertisements cannot establish market-wide demand or candidate skills.",
        parents, {"postings": n}, "note")
    if n < policy.sample[1]:
        add("sample", f"Only {n} relevant postings were collected.", parents, {"postings": n})
    for key, item in metrics.items():
        counts = {"support": item.supporting_sample_size, "population": item.eligible_sample_size,
                  **item.quality_counts}
        for warning in item.validation_warnings:
            add("validation", warning, [key], counts)
        if key not in parents:
            continue
        if key == "compensation.estimate" and not item.available and not counts.get("excluded"):
            continue
        if key == "compensation.salary" and not item.available and n:
            add("availability", "No usable employer-disclosed salaries.", [key], counts)
        if key == "skills.dataset_coverage" and not item.available and n:
            add("availability", "No successfully analysed descriptions.", [key], counts)
        if key.startswith("compensation.") and 0 < counts["support"] < n and item.base_level != "High":
            source = "disclosed salaries" if key.endswith("salary") else "provider estimates"
            add("compensation", f"Only {counts['support']} of {n} postings have usable {source}.", [key], counts)
        for note in item.limitations + item.downgrade_reasons:
            if note.startswith(("Coverage of", "No usable observations", "Evidence checks")) or "fall below" in note:
                continue
            category = key.split(".")[0]
            for token, kind in (("budget", "budget"), ("currency", "currency"),
                                ("annualization", "normalization"), ("Relevance", "relevance"),
                                ("Provider retrieval", "search"), ("Search minimum", "search"),
                                ("shortened", "description")):
                if token in note:
                    category = kind
                    break
            if category in ("search", "relevance", "budget"):
                counts_for_note = {"postings": n}
            else:
                counts_for_note = counts
            severe = note in item.downgrade_reasons or (item.level == "Low" and category in ("demand", "skills", "currency"))
            severity = "major" if severe else "note"
            add(category, note, [key], counts_for_note, severity)
    return sorted(issues.values(), key=lambda x: (x.severity, x.category != "validation", x.limitation_id))
