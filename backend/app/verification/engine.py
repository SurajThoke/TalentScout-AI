"""Local audit. The only inputs are a candidate, the research checkpoint and settings."""
from collections import Counter
from time import perf_counter

from app.schemas.evidence import VerificationClaim, VerificationCheck, VerificationIssue, VerificationResult
from app.services.brief_templates import project
from app.services.report_context import public
from app.verification.canonical import rebuild
from app.verification.consistency import execution, excerpts, recommendations
from app.verification.policy import LIMITATIONS, VERSION, fingerprint, risky


class Audit:
    def __init__(self):
        self.claims = {}
        self.checks = []
        self.issues = []

    def compare(self, key, actual, expected, rule="canonical equality", *, status=None,
                record=None, confidence=None, refs=None, unit=None, metric=None, ids=None):
        section = key.split(".")[0]
        if record:
            refs, ids = [record.evidence_id], record.supporting_posting_ids
            metric, unit = record.metric_id, record.unit
        if not status:
            if actual is None and expected is None:
                status = "not_applicable"
            elif actual == expected and type(actual) is type(expected):
                status = "passed"
            elif (isinstance(expected, float) and isinstance(actual, float)
                  and key.endswith(("percentage", "coverage", "median", "percentile_25", "percentile_75"))
                  and actual == round(expected, 2)):
                status, rule = "passed", "rounded to two decimals"
            else:
                status = "failed"
        blocked = status == "failed"
        warning = status == "not_automatically_verifiable"
        severity = "critical" if blocked else "warning" if warning else "informational"
        explanation = {
            "passed": "Consistent with collected evidence.",
            "failed": "Unsupported or inconsistent with canonical evidence.",
            "not_applicable": "Unavailable in both records.",
            "not_automatically_verifiable": "Interpretation requires human review.",
        }[status]
        if key in self.claims:
            raise ValueError("Duplicate claim ID")
        # Keep large successful records in the brief once. Failed checks retain both full values.
        if status == "passed" and section == "evidence" and record:
            actual = expected = record.computed_value
        self.claims[key] = VerificationClaim(claim_id=key, section=section, category=section,
            metric_id=metric or key, reported=actual, unit=unit, evidence_ids=refs or [],
            posting_ids=ids or [], confidence=confidence)
        self.checks.append(VerificationCheck(check_id="check."+key, claim_id=key, rule=rule,
            reported=actual, expected=expected, status=status, severity=severity,
            explanation=explanation, evidence_ids=refs or []))
        if blocked or warning:
            invalid_id = None
            if section == "evidence" and record and isinstance(actual, dict):
                cited = list(actual.get("supporting_posting_ids", []))
                cited.extend(ref["posting_id"] for ref in actual.get("references", []))
                allowed = set(record.supporting_posting_ids)
                invalid_id = next((pid for pid in cited if pid not in allowed), None)
                if invalid_id:
                    rule = "Invalid evidence reference"
            self.issues.append(VerificationIssue(issue_id="issue."+key, claim_id=key, category=section,
                posting_id=invalid_id,
                severity=severity, description=rule + ". " + explanation, blocks_publication=blocked,
                strategy="Rebuild from canonical records or withhold." if blocked else "Disclose limitation."))

    def finish(self, start, digest, history):
        counts = Counter(c.status for c in self.checks)
        passed = [c.claim_id for c in self.checks if c.status == "passed"]
        failed = [c.claim_id for c in self.checks if c.status == "failed"]
        history = list(history)
        if history:
            last = history[-1]
            fixed = [k for k in last.affected_ids if k in passed or (
                k.startswith("narrative.") and k not in self.claims and not failed)]
            history[-1] = last.model_copy(update={"corrected_ids": fixed})
        return VerificationResult(policy_version=VERSION, status="failed" if failed else "verified",
            verified_claim_ids=passed, invalid_claim_ids=failed, inspected=len(self.claims),
            passed=len(passed), failed=len(failed), not_applicable=counts["not_applicable"],
            unverified=counts["not_automatically_verifiable"], critical_count=len(failed),
            warning_count=counts["not_automatically_verifiable"], claims=list(self.claims.values()),
            checks=self.checks, issues=self.issues, publication_eligible=not failed, digest=digest,
            history=history, correction_attempt_count=sum(h.strategy == "rebuild" for h in history),
            duration_seconds=perf_counter()-start, limitations=LIMITATIONS)


def structured(audit, candidate, expected):
    ledger = {r.metric_id: r for r in expected.evidence}
    for section, value in expected.model_dump(mode="json", exclude={"verification"}).items():
        actual = candidate.get(section)
        if section == "evidence":
            audit.compare("evidence.order", [r["evidence_id"] for r in actual],
                          [r["evidence_id"] for r in value], "ordered unique ledger IDs")
            for i, row in enumerate(value):
                # The full record includes URL, provider, support, excerpt, unit and denominator.
                record = ledger[row["metric_id"]]
                audit.compare("evidence."+record.metric_id, actual[i] if i < len(actual) else None,
                              row, "recomputed metric and source records", record=record)
        elif isinstance(value, dict) and isinstance(actual, dict):
            for field in sorted(set(value) | set(actual)):
                key = section+"."+field
                metric = key
                if section == "compensation":
                    metric = "salary."+field if "salary."+field in ledger else "compensation.salary."+field
                conf = expected.confidence.get(field if section == "confidence" else metric)
                kwargs = dict(record=ledger.get(metric), confidence=conf.level if conf else None,
                              refs=conf.evidence_ids if conf else [])
                if section == "skills" and field in ("frequencies", "preferred", "required"):
                    rows = actual.get(field) or []
                    audit.compare(key, [x["canonical_name"] for x in rows],
                                  [x["canonical_name"] for x in value[field]], "skill ranking")
                    kind = "mentioned" if field == "frequencies" else field
                    for i, row in enumerate(value[field]):
                        name = row["canonical_name"]
                        skill_metric = f"skills.{kind}.{name}"
                        audit.compare(key+"."+name, rows[i] if i < len(rows) else None, row,
                                      "unique postings, percentages, primary classes, aliases and excerpts",
                                      record=ledger[skill_metric], confidence=expected.confidence[skill_metric].level)
                elif section in ("insights", "recommendations") and isinstance(value.get(field), list) and (
                        section == "insights" or field == "items"):
                    rows = actual.get(field) or []
                    audit.compare(key+".length", len(rows), len(value[field]))
                    for i, row in enumerate(value[field]):
                        audit.compare(key+"."+str(i), rows[i] if i < len(rows) else None, row,
                                      "metric, confidence, wording and supporting IDs",
                                      refs=row["evidence_ids"], confidence=row["confidence"])
                else:
                    audit.compare(key, actual.get(field), value.get(field), **kwargs)
        else:
            audit.compare(section, actual, value, "constrained template or canonical value")


def narrative(audit, state, cfg):
    draft = state["report"].get("draft")
    if draft:
        draft = public(draft, cfg)
        prose = {k: draft[k] for k in ("summary", "title_reason", "salary_reason", "skills_reason")}
        for token in ("{scope}", "{volume}", "{finding}"):
            prose["summary"] = prose["summary"].replace(token, "")
        prose.update({k: draft[k]["text"] for k in ("demand", "compensation", "skills")})
        prose.update({f"limit.{i}": x for i, x in enumerate(draft.get("additional_limitations", []))})
        for key, text in prose.items():
            audit.compare("narrative."+key, text, None, "free prose risk screen",
                          status="failed" if risky(text) else "not_automatically_verifiable")


def verify(state, brief, cfg, history=()):
    start = perf_counter()
    audit = Audit()
    digest = ""
    try:
        canonical = rebuild(state, cfg)
        expected = project(canonical, cfg)
        payload = brief.model_dump(mode="json", exclude={"verification"})
        if brief.verification and not brief.verification.publication_eligible:
            audit.compare("security.prior_decision", False, True, "invalid attached verification metadata")
        payload["generation"]["verification"] = "pending"
        cleaned = public(payload, cfg)
        audit.compare("security.public", cleaned == payload, True, "no private configuration")
        structured(audit, cleaned, expected)
        narrative(audit, state, cfg)
        execution(audit, state, cleaned, canonical, cfg)
        recommendations(audit, canonical, cleaned, cfg)
        excerpts(audit, state, cleaned)
        digest = fingerprint(brief) if not any(i.blocks_publication for i in audit.issues) else ""
    except (ValueError, TypeError, AttributeError, KeyError, IndexError, ArithmeticError):
        audit.compare("research.integrity", False, True, "canonical inputs or candidate could not be validated")
    return audit.finish(start, digest, history)
