"""Phase 10 model output validation and assembly."""
import re

from app.schemas.market_brief import BriefDraft, SUMMARY_CAVEAT
from app.services.brief_templates import executive, number, project
from app.services.report_context import SECTIONS


def assemble(state, cfg):
    return project(state, cfg)


def validate(raw, context):
    draft = BriefDraft.model_validate(raw)
    opt = context["choices"]
    if draft.recommended_title != opt["title"] or draft.priority_skills != opt["priority_skills"]:
        raise ValueError("Copy title and skill references from choices")
    if draft.salary_reference != opt["salary_reference"]:
        raise ValueError("Unsupported benchmark reference")
    prose = [draft.title_reason, draft.salary_reason, draft.skills_reason, *draft.additional_limitations]
    for section, key in SECTIONS.items():
        row = getattr(draft, section)
        refs = context["metrics"][key]["evidence"]
        if row.metric_id != key or not set(row.evidence_ids) <= refs.keys() or bool(refs) != bool(row.evidence_ids):
            raise ValueError(f"Use only the {section} metric and its evidence IDs")
        if row.employer is not None:
            raise ValueError("Leave employer null")
        prose.append(row.text)
    caveat = draft.summary_caveat
    if "{" in caveat or "}" in caveat:
        # Diagnose legacy templates without echoing untrusted model text.
        counts = ", ".join(f"{name}={caveat.count('{' + name + '}')}"
                           for name in ("scope", "volume", "finding"))
        raise ValueError(f"Forbidden braces in summary_caveat. Exact placeholder counts ({counts}). "
                         "Remove all placeholders and return one qualitative sentence.")
    if re.search(r"\d", caveat):
        raise ValueError("Numbers in summary_caveat. " + SUMMARY_CAVEAT)
    if not re.fullmatch(r"[^.!?]+\.", caveat):
        raise ValueError("Invalid sentence in summary_caveat. " + SUMMARY_CAVEAT)
    prose.append(caveat)
    for text in prose:
        if len(text) > 350 or re.search(
            r"[\d{}$%<>]|https?:|growth|growing|scarce|shortage|guarantee|applicants?|time.to.hire|"
            r"candidate supply|hard to fill|competitive|favourable|outperform|increas|declin", text, re.I
        ):
            raise ValueError("Use concise qualitative sample language without figures or market claims")
    return draft
