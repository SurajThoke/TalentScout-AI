"""One observation per retained posting, with shared support for charts and evidence."""

import re
from collections import Counter, defaultdict
from datetime import timedelta, timezone

from app.analytics.statistics import ordered_unique, percentage
from app.schemas.analysis import DemandAnalysis, Frequency

BUCKETS = ("0-7", "7-14", "14-21", "21-30", "over_30", "unknown")
UNKNOWN = {"", "unknown", "anonymous", "confidential", "not disclosed", "n/a", "undisclosed",
           "confidential employer", "not specified", "company confidential"}


def title_key(value):
    return " ".join(value.casefold().split())


def employer_key(value):
    name = title_key(value or "")
    if name in UNKNOWN:
        return None
    name = re.sub(r"[.,'’]", "", name)
    name = re.sub(r"[-_()\s]+", " ", name).strip()
    name = re.sub(r"\b(pvt|private) (ltd|limited)$", "private limited", name)
    name = re.sub(r"\bltd$", "limited", name)
    name = re.sub(r"\binc$", "incorporated", name)
    return name if name not in UNKNOWN and any(c.isalnum() for c in name) else None


def rank(groups, population, plan):
    results = []
    alternatives = {title_key(t) for t in plan.alternative_titles} if plan else set()
    for key, observations in groups.items():
        counts = Counter(observations.values())
        names = sorted(counts, key=lambda name: (-counts[name], name))
        category = "employer"
        if plan:
            category = ("primary" if key == title_key(plan.primary_title) else
                        "alternative" if key in alternatives else "other")
        results.append(Frequency(canonical=key, display_name=names[0], aliases=names,
                                 count=len(observations), percentage=percentage(len(observations), population),
                                 category=category, supporting_posting_ids=sorted(observations)))
    return sorted(results, key=lambda item: (-item.count, item.canonical))


def analyze(postings, plan, reference, windows=()):
    if reference.utcoffset() is None:
        raise ValueError("Analysis reference requires a timezone")
    reference = reference.astimezone(timezone.utc)
    rows = ordered_unique(postings)
    n = len(rows)
    employers, titles = defaultdict(dict), defaultdict(dict)
    support = defaultdict(list)
    fields = ("location", "employment_type", "work_mode", "seniority")
    dates = Counter()
    distributions = {k: Counter() for k in fields}
    future = 0
    for p in rows:
        pid = p.posting_id
        key = employer_key(p.company_name)
        if key:
            employers[key][pid] = p.company_name
        support["known_employer_count" if key else "missing_employer_count"].append(pid)
        titles[title_key(p.title)][pid] = p.title
        for field in fields:
            value = str(getattr(p, field) or "unknown")
            distributions[field][value] += 1
            support[f"{field}.{value}"].append(pid)

        bucket = "unknown"
        if p.published_at and p.published_at <= reference:
            published = p.published_at.astimezone(timezone.utc)
            age = reference - published
            dates[published.date()] += 1
            support[f"date.{published.date()}"].append(pid)
            bucket = "over_30"
            for days, label in zip((7, 14, 21, 30), BUCKETS):
                if age <= timedelta(days=days):
                    bucket = label
                    break
            for days in (7, 14, 30):
                if age <= timedelta(days=days):
                    support[f"last_{days}_days"].append(pid)
        elif p.published_at:
            future += 1
        support[f"freshness.{bucket}"].append(pid)

    companies = rank(employers, n, None)
    variants = rank(titles, n, plan)
    buckets = {k: len(support[f"freshness.{k}"]) for k in BUCKETS}
    counts = {k: len(support[k]) for k in ("known_employer_count", "missing_employer_count",
                                           "last_7_days", "last_14_days", "last_30_days")}
    limitations = ["Collected advertisements only. No inference about hires, supply or growth."]
    if future:
        limitations.append(f"{future} future publication timestamps classified as unknown.")
    return DemandAnalysis(
        reference_time=reference, search_windows_days=sorted(set(windows)), total_relevant_unique=n,
        unique_employers=len(companies), employers=companies, titles=variants,
        top_employers={g.display_name: g.count for g in companies[:5]},
        title_distribution={g.canonical: g.count for g in variants},
        date_distribution=dict(sorted(dates.items())), distributions=distributions,
        freshness_buckets=buckets, older_than_30_days=buckets["over_30"],
        missing_date_count=buckets["unknown"], supporting_posting_ids=[p.posting_id for p in rows],
        metric_support=dict(support), limitations=limitations, **counts)

