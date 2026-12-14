from collections import Counter

from app.schemas import DataQualityReport


def rate(count, total):
    return round(100 * count / total, 2) if total else None


def report(state):
    rows = state["relevant_postings"]
    n = len(rows)
    counts = Counter(a.classification for a in state["assessments"])
    raw = sum(a.returned_postings for a in state["search_attempts"])
    normalized = sum(a.normalized_postings for a in state["search_attempts"])
    total = len(state["observations"])
    unique = len(state["canonical"])
    near = sum(d.method == "near" for d in state["duplicates"])
    missing = {k: sum(not getattr(p, k) for p in rows)
               for k in ("description", "company_name", "source_url", "published_at")}
    salaries = Counter(p.salary.source for p in rows if p.salary and not p.salary.malformed
                       and p.salary.range_issue != "Reversed range"
                       and (p.salary.minimum is not None or p.salary.maximum is not None))
    warnings = [f"Missing {k} on {v} retained postings." for k, v in missing.items() if v]
    exclusions = Counter()
    for assessment in state["assessments"]:
        if assessment.classification == "relevant":
            continue
        if assessment.hard_exclusion:
            exclusions[assessment.hard_exclusion] += 1
        elif assessment.unknown:
            exclusions["Unconfirmed " + ", ".join(assessment.unknown)] += 1
        elif "location" in assessment.mismatched:
            exclusions["Requested location unconfirmed"] += 1
        elif "skills" in assessment.mismatched:
            exclusions["Required skills unconfirmed"] += 1
        elif "title" in assessment.mismatched:
            exclusions["Insufficient title match"] += 1
        else:
            exclusions["Relevance threshold not met"] += 1
    warnings.extend(f"{reason} ({count} excluded)." for reason, count in exclusions.most_common())
    if normalized > total:
        warnings.append(f"Excluded {normalized-total} normalized postings above the run cap.")
    if salaries["employer-disclosed"] < n:
        warnings.append("Employer-disclosed salary evidence is incomplete.")
    if any("Salary differs" in d.explanation for d in state["duplicates"]):
        warnings.append("Conflicting salary observations kept separately.")
    if any(a.review_required and a.classification == "relevant" for a in state["assessments"]):
        warnings.append("Some retained postings have unverified criteria.")
    ages = [(p.retrieved_at - p.published_at).total_seconds() / 86400 for p in rows if p.published_at]
    return DataQualityReport(
        raw_received=raw, normalized=normalized, rejected_raw=raw-normalized, over_capacity=normalized-total,
        total_collected=total, unique_postings=unique,
        relevant_postings=n, duplicates=total-unique, near_duplicates=near, exact_duplicates=total-unique-near,
        irrelevant=counts["irrelevant"], borderline=counts["borderline"],
        insufficient_information=counts["insufficient_information"],
        missing_description_count=missing["description"], missing_employer_count=missing["company_name"],
        missing_source_url_count=missing["source_url"], missing_date_count=missing["published_at"],
        employer_disclosed=salaries["employer-disclosed"], provider_estimated=salaries["provider-estimated"],
        unknown_salary_source=salaries["unknown"], salary_available=salaries.total(),
        duplicate_rate=rate(total-unique, total), acceptance_rate=rate(n, unique),
        description_coverage=rate(n-missing["description"], n), employer_coverage=rate(n-missing["company_name"], n),
        date_coverage=rate(len(ages), n), source_url_coverage=rate(n-missing["source_url"], n),
        salary_availability=rate(salaries.total(), n), skill_eligible=0, skill_successful=0,
        skill_extraction_coverage=None, warnings=warnings,
        **{f"last_{d}_days": sum(0 <= age <= d for age in ages) for d in (7, 14, 30)})

