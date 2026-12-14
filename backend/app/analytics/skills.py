"""Global posting-level sets drive both chart and evidence values."""
from collections import Counter, defaultdict
from hashlib import sha256
import json

from app.analytics.skill_normalization import CATEGORY, normalize
from app.analytics.statistics import percentage
from app.schemas.analysis import SkillAnalysis, SkillFrequency
from app.schemas.evidence import EvidenceRecord, EvidenceReference

PRIORITY = ("required", "preferred", "unspecified")


def aggregate(plan, batches):
    by_skill = defaultdict(lambda: defaultdict(list))
    success, tried = set(), set()
    eligible = set(plan["rows"])
    notes = ["Only available descriptions analysed. Model interpretation can be wrong."]
    for batch in batches:
        if batch.issue:
            notes.append(f"Extraction encountered {batch.issue}. See batch results for affected IDs.")
        if batch.usage and batch.usage.api_requests:
            tried.update(batch.posting_ids)
        for pid, result in batch.extraction_results.items():
            if pid not in eligible:
                raise ValueError("Extraction outside planned sample")
            success.add(pid)
            for mention in result.mentions:
                if mention.excerpt not in " ".join(plan["rows"][pid]["description"].split()):
                    raise ValueError("Unsupported skill excerpt")
                by_skill[normalize(mention.name, mention.excerpt)][pid].append(mention)
    failed, skipped = tried-success, eligible-tried-success
    if failed or skipped or plan["ineligible"]:
        notes.append("Incomplete coverage. Missing results do not establish absence.")
    if plan["truncated"]:
        notes.append(f'{len(plan["truncated"])} descriptions shortened.')
    total = len(eligible) + len(plan["ineligible"])
    n = len(success)
    with_mentions = {pid for support in by_skill.values() for pid in support}
    if n > len(with_mentions):
        notes.append(f"{n - len(with_mentions)} of {n} analysed descriptions yielded no validated skill mentions. "
                     "Coverage measures processing success. Available text may omit requirements.")
    ranks = {key: [] for key in ("all", "required", "preferred")}
    categories = defaultdict(set)
    for name, support in sorted(by_skill.items()):
        # Each posting contributes at most one vote per category, even on replay.
        votes = Counter(category for mentions in support.values() for category in {m.category for m in mentions})
        category = CATEGORY.get(name, min(votes, key=lambda k: (-votes[k], k)))
        categories[category].update(support)
        primary = {pid: min((m.requirement for m in mentions), key=PRIORITY.index)
                   for pid, mentions in support.items()}
        for kind, rank in ranks.items():
            ids = sorted(pid for pid in support if kind == "all" or primary[pid] == kind)
            if not ids:
                continue
            classes = {k: [pid for pid in ids if primary[pid] == k] for k in PRIORITY}
            rank.append(SkillFrequency(
                canonical_name=name, category=category, supporting_count=len(ids),
                supporting_posting_ids=ids, eligible_analysed=n, percentage=percentage(len(ids), n),
                dataset_percentage=percentage(len(ids), total), classification_ids=classes,
                classification_counts={k: len(v) for k, v in classes.items()},
                aliases=sorted({m.name for pid in ids for m in support[pid]}),
                excerpts={pid: sorted({m.excerpt for m in support[pid]
                                      if kind == "all" or m.requirement == kind}) for pid in ids}))
    for rank in ranks.values():
        rank.sort(key=lambda x: (-x.supporting_count, x.canonical_name.casefold(), x.canonical_name))
    top_n = plan.get("top_n", 20)
    return SkillAnalysis(
        total_relevant=total, total_eligible=len(eligible), successfully_analysed=n,
        failed_extractions=len(failed), successful_ids=sorted(success), failed_ids=sorted(failed),
        unprocessed_ids=sorted(skipped), ineligible_ids=plan["ineligible"],
        extraction_coverage=percentage(n, len(eligible)), dataset_coverage=percentage(n, total),
        frequencies=ranks["all"], required=ranks["required"], preferred=ranks["preferred"],
        category_counts={k: len(v) for k, v in categories.items()},
        technical=[r.canonical_name for r in ranks["all"] if r.category in
                   {"language", "framework", "database", "cloud", "devops", "analytics", "ai", "security"}][:top_n],
        soft=[r.canonical_name for r in ranks["all"] if r.category == "soft"][:top_n],
        limitations=list(dict.fromkeys(notes)))


def evidence(postings, analysis):
    index = {p.posting_id: p for p in postings}
    records = []

    def emit(metric, ids, population, excerpts, method):
        refs = []
        for pid in ids:
            job = index[pid]
            quotes = excerpts.get(pid, [])
            if any(q not in " ".join((job.description or "").split()) for q in quotes):
                raise ValueError("Invalid skill evidence")
            refs.append(EvidenceReference(posting_id=pid, provider=job.provider, source_url=job.source_url,
                                          field_reference="description", excerpt=quotes[0] if quotes else None))
        key = json.dumps(["skills." + metric, ids, population])
        records.append(EvidenceRecord(
            evidence_id="metric:" + sha256(key.encode()).hexdigest(), metric_id="skills." + metric,
            computed_value=percentage(len(ids), population), unit="percent", supporting_posting_ids=ids,
            supporting_count=len(ids), eligible_count=population, methodology=method,
            references=refs, limitations=analysis.limitations))

    emit("coverage", analysis.successful_ids, analysis.total_eligible, {},
         "Validated results including empty lists divided by eligible descriptions.")
    emit("dataset_coverage", analysis.successful_ids, analysis.total_relevant, {},
         "Validated results divided by all relevant postings.")
    categories = defaultdict(dict)
    for kind, rows in (("mentioned", analysis.frequencies), ("required", analysis.required),
                       ("preferred", analysis.preferred)):
        for row in rows:
            emit(kind + "." + row.canonical_name, row.supporting_posting_ids,
                 analysis.successfully_analysed, row.excerpts,
                 f"Distinct {kind} postings divided by successful extractions. Required precedes preferred.")
            if kind == "mentioned":
                categories[row.category].update(row.excerpts)
    for category, quotes in sorted(categories.items()):
        emit("category." + category, sorted(quotes), analysis.successfully_analysed, quotes,
             "Postings mentioning any skill in this category divided by successful extractions.")
    return records
