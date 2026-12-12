"""Evaluate each metric against a locally reconstructed evidence ledger."""
from collections import Counter, defaultdict

from app.analytics import compensation, demand, evidence_builder, skills
from app.analytics.confidence_policy import grade, weaker
from app.analytics.statistics import percentage
from app.schemas.common import ConfidenceLevel as Level
from app.schemas.evidence import ConfidenceAssessment


class Evaluation:
    def __init__(self, state, policy):
        self.state = state
        self.policy = policy
        dataset = state["dataset"]
        self.posts = dataset.postings
        self.population = {p.posting_id for p in self.posts}
        self.n = len(self.posts)
        self.results = {}
        self.records = defaultdict(list)
        for row in state["evidence_records"]:
            self.records[row.metric_id].append(row)
        self.ids = Counter(r.evidence_id for r in state["evidence_records"])
        self.search_caps = []
        if any(c.status != "completed" for a in dataset.attempts for c in a.calls):
            self.search_caps.append("Provider retrieval was partial or failed.")
        if not dataset.sufficiency.minimum_met:
            self.search_caps.append(f"Search minimum of {dataset.sufficiency.minimum} postings was missed.")
            self.search_caps.extend(x for x in dataset.sufficiency.reasons if "budget" in x.lower())
        q = dataset.quality
        if q.borderline or q.insufficient_information:
            self.search_caps.append(f"Relevance unresolved for {q.borderline + q.insufficient_information} postings.")

    def assess(self, key, label, count, expected, *, coverage=None, caps=(), notes=(),
               parent=None, valid=True, observed_zero=False, present=True, counts=None, eligible_rate=None):
        policy = self.policy
        total = self.n if parent is None else parent.supporting_sample_size
        valid = valid and 0 <= count <= total
        if not 0 <= count <= total:
            count = 0
        rate = percentage(count, total)
        thresholds = policy.sample if parent is None else policy.finding
        base = grade(count, thresholds)
        rules = [f"Medium/High support thresholds {thresholds[0]}/{thresholds[1]}"]
        reasons = []
        if base != Level.HIGH:
            reasons.append(f"{count} supporting postings fall below {thresholds[0] if base == Level.LOW else thresholds[1]}.")
        if coverage:
            rules.append(f"Medium/High coverage thresholds {coverage[0]}%/{coverage[1]}%")
            band = grade(rate or 0, coverage)
            if band != Level.HIGH and rate is not None:
                reasons.append(f"Coverage of {rate:.1f}% falls below {coverage[0] if band == Level.LOW else coverage[1]}%.")
            base = weaker(base, band)
        level = base
        if parent is None:
            caps = [*self.search_caps, *caps]
        else:
            rules.append("Cannot exceed extraction confidence.")
            if weaker(base, parent.level) != base:
                reasons.append("Limited by extraction confidence.")
            level = weaker(base, parent.level)
        if caps:
            rules.append("Quality concerns cap confidence at Medium.")
            reasons.extend(caps)
            level = weaker(level, Level.MEDIUM)

        warnings, refs = [], []
        if present:
            if not valid or (count and not expected):
                warnings.append(f"{key} has inconsistent analytical inputs.")
            for row in expected:
                if (self.records.get(row.metric_id) != [row] or self.ids[row.evidence_id] != 1
                        or not set(row.supporting_posting_ids) <= self.population):
                    warnings.append(f"{row.metric_id} evidence is missing or inconsistent.")
                else:
                    refs.append(row.evidence_id)
        available = present and (count > 0 or observed_zero)
        if warnings:
            level = Level.LOW
            reasons.append("Evidence checks failed.")
            refs = []
        if not available:
            level = Level.LOW
            reasons.append("No usable observations.")
        explanation = f"{level} confidence in {label}. {count} of {total} postings support this measure."
        if warnings:
            explanation = f"{level} confidence in {label}. Reported support of {count}/{total} could not be verified."
        if not available:
            explanation += " Finding unavailable."
        self.results[key] = ConfidenceAssessment(
            assessment_id="confidence:" + key, metric_id=key, base_level=base, level=level,
            supporting_sample_size=count, eligible_sample_size=total, coverage_percentage=rate,
            evidence_ids=refs, rules=rules, downgrade_reasons=list(dict.fromkeys(reasons)),
            available=available, justification=explanation[:500], validation_warnings=warnings,
            quality_counts=counts or {}, eligible_extraction_coverage=eligible_rate,
            limitations=list(dict.fromkeys(notes)))

    def evaluate_demand(self):
        d = self.state["demand_analysis"]
        self.rebuilt = demand.analyze(self.posts, self.state["search_plan"], self.state["analysis_reference"])
        rows = evidence_builder.build(self.posts, self.rebuilt, [], None)
        known = self.rebuilt.known_employer_count
        dated = self.n - self.rebuilt.missing_date_count
        located = sum(bool(p.location and p.location.casefold() not in demand.UNKNOWN) for p in self.posts)
        metrics = [
            ("total_relevant_unique", "observed posting volume", self.n, ("total_relevant_unique",),
             ("total_relevant_unique", "supporting_posting_ids"), None),
            ("unique_employers", "distinct employers", known, ("unique_employers",),
             ("unique_employers", "known_employer_count"), "identifiable employers"),
            ("employer_rankings", "employer rankings", known, ("employer.", "known_employer_count"),
             ("employers", "top_employers"), "identifiable employers"),
            ("freshness", "publication dates", dated, ("freshness.", "last_", "missing_date_count"),
             ("freshness_buckets", "last_7_days", "last_14_days", "last_30_days", "missing_date_count"),
             "valid publication dates"),
            ("titles", "title distribution", self.n, ("title.",), ("titles", "title_distribution"), None),
            ("locations", "location distribution", located, ("location.",), (), "known locations")]
        for key, label, count, prefixes, fields, missing in metrics:
            expected = [r for r in rows if r.metric_id.removeprefix("demand.").startswith(prefixes)]
            valid = d is not None and all(getattr(d, f) == getattr(self.rebuilt, f) for f in fields)
            if key == "locations" and d:
                valid = d.distributions.get("location") == self.rebuilt.distributions["location"]
            self.assess("demand." + key, label, count, expected, valid=valid, present=d is not None,
                        counts={"missing": self.n - count},
                        observed_zero=key == "total_relevant_unique",
                        coverage=self.policy.coverage if missing else None,
                        notes=[f"{self.n-count} postings lack {missing}."] if count < self.n else [])

    def evaluate_compensation(self, cfg):
        c = self.state["compensation_analysis"]
        salaries = self.state["normalized_salaries"]
        rows, rebuilt = [], None
        if c:
            try:
                rebuilt = compensation.analyze(salaries, self.state["search_plan"].preferred_currency, cfg)
                rows = evidence_builder.build(self.posts, self.rebuilt, salaries, rebuilt)
            except (ValueError, ArithmeticError, TypeError):
                rebuilt = None
        for estimated, key, label in ((False, "compensation.salary", "usable disclosed salaries"),
                                      (True, "compensation.estimate", "provider estimates")):
            summary = c.estimates if c and estimated else c
            if not summary:
                self.assess(key, label, 0, [], present=False, notes=[f"No analysis for {label}."])
                continue
            support = set(summary.supporting_posting_ids)
            expected = [r for r in rows if r.metric_id.startswith(key + ".")
                        or (not estimated and r.metric_id == "salary.usable_percentage")]
            valid = rebuilt is not None and (summary == rebuilt.estimates if estimated else
                    all(getattr(c, field) == getattr(rebuilt, field) for field in
                        ("total_eligible", "usable_normalized", "supporting_posting_ids", "usable_percentage",
                         "currency", "period", "median", "minimum", "maximum", "percentile_25", "percentile_75")))
            caps, notes = [], []
            if estimated and support:
                caps.append("Provider estimates do not establish employer offers.")
            elif not estimated:
                if c.unknown_source:
                    notes.append(f"{c.unknown_source} salary sources unknown.")
                if c.missing_salary:
                    notes.append(f"{c.missing_salary} postings lack salary data.")
            origin = "provider-estimated" if estimated else "employer-disclosed"
            exclusions = Counter(r.exclusion_reason for r in salaries if r.origin == origin and r.exclusion_reason)
            for reason, number in sorted(exclusions.items()):
                notes.append(f"{number} excluded from {label} ({reason}).")
            converted = sum(bool(r.conversion_assumptions) for r in salaries if r.posting_id in support)
            flagged = len(support.intersection(pid for group in c.diagnostics.values() for pid in group))
            if converted:
                caps.append(f"{converted} {label} rely on annualization assumptions.")
            if flagged:
                caps.append(f"{flagged} {label} have unusual ranges or values.")
            self.assess(key, label, len(support), expected, valid=valid, caps=caps, notes=notes,
                        counts={"annualized": converted, "flagged": flagged, "missing": c.missing_salary,
                                "unknown_source": c.unknown_source, "excluded": sum(exclusions.values()),
                                "currency_exclusions": sum(v for k, v in exclusions.items() if "currency" in k)},
                        coverage=self.policy.salary)

    def evaluate_skills(self):
        a = self.state["skill_analysis"]
        key = "skills.dataset_coverage"
        if not a:
            self.assess(key, "skill extraction", 0, [], present=False, notes=["Skill extraction unavailable."])
            return
        plan = self.state["skill_plan"]
        success = set(a.successful_ids)
        truncated = len(success.intersection(plan["truncated"]))
        failures = sum(bool(b.failed_ids or b.issue) for b in self.state["batch_results"])
        caps, notes = [], []
        if truncated:
            target = caps if percentage(truncated, len(success)) >= self.policy.extensive_truncation else notes
            target.append(f"{truncated} analysed descriptions were shortened.")
        if failures:
            notes.append(f"{failures} batch attempts encountered failures, including retries.")
        if a.failed_ids or a.unprocessed_ids:
            caps.append(f"{len(a.failed_ids)} extractions failed and {len(a.unprocessed_ids)} remain unprocessed.")
        if a.ineligible_ids:
            notes.append(f"{len(a.ineligible_ids)} postings lack eligible descriptions.")
        if plan.get("blocked") or (plan.get("queue") and not plan.get("stopped")):
            notes.append("Skill token or call budget limited extraction.")
        population = a.successful_ids + a.ineligible_ids + a.failed_ids + a.unprocessed_ids
        valid = (len(population) == self.n == a.total_relevant and set(population) == self.population
                 and a.total_eligible == len(plan["rows"]) == self.n - len(a.ineligible_ids)
                 and success == {pid for b in self.state["batch_results"] for pid in b.successful_ids}
                 and a.successfully_analysed == len(success)
                 and a.dataset_coverage == percentage(len(success), self.n)
                 and a.extraction_coverage == percentage(len(success), a.total_eligible))
        try:
            # Reconstruct from validated batches so a changed finding cannot validate itself.
            rebuilt = skills.aggregate(plan, self.state["batch_results"])
            rebuilt.limitations = a.limitations
            rows = skills.evidence(self.posts, rebuilt)
            valid = valid and all(getattr(a, field) == getattr(rebuilt, field) for field in
                                  ("successful_ids", "failed_ids", "ineligible_ids", "unprocessed_ids"))
        except (KeyError, ValueError):
            rows, valid = [], False
        self.assess(key, "skill extraction", len(success), rows[:2], valid=valid, caps=caps,
                    counts={"eligible": a.total_eligible, "failed": len(a.failed_ids),
                            "unprocessed": len(a.unprocessed_ids), "ineligible": len(a.ineligible_ids),
                            "truncated": truncated, "failed_attempts": failures},
                    eligible_rate=percentage(len(success), a.total_eligible) if valid else None,
                    notes=notes, coverage=self.policy.coverage)
        index = {r.metric_id: r for r in rows}
        for kind, findings in (("mentioned", a.frequencies), ("required", a.required), ("preferred", a.preferred)):
            for finding in findings:
                metric = f"skills.{kind}.{finding.canonical_name}"
                row = index.get(metric)
                ok = (row is not None and set(row.supporting_posting_ids) <= success
                      and row.supporting_posting_ids == finding.supporting_posting_ids
                      and all(ref.excerpt in finding.excerpts.get(ref.posting_id, []) for ref in row.references)
                      and len(set(row.supporting_posting_ids)) == finding.supporting_count
                      and finding.eligible_analysed == len(success) and row.computed_value == finding.percentage
                      and all(ref.excerpt for ref in row.references))
                self.assess(metric, f"{kind} skill {finding.canonical_name}", finding.supporting_count,
                            [row] if row else [], valid=ok, parent=self.results[key])
