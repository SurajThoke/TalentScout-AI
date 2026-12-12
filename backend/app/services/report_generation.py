"""Phase 10 model output validation and assembly."""
import re

from app.schemas.market_brief import BriefDraft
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
    summary = draft.summary
    for token in ("{scope}", "{volume}", "{finding}"):
        if summary.count(token) != 1:
            raise ValueError("Use each required summary placeholder once")
        summary = summary.replace(token, "")
    prose.append(summary)
    for text in prose:
        if len(text) > 350 or re.search(
            r"[\d{}$%<>]|https?:|growth|growing|scarce|shortage|guarantee|applicants?|time.to.hire|"
            r"candidate supply|hard to fill|competitive|favourable|outperform|increas|declin", text, re.I
        ):
            raise ValueError("Use concise qualitative sample language without figures or market claims")
    return draft
