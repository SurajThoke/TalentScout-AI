"""Deterministic checks supplement Gemini's uncertainty flags."""

import re

from app.agent.prompts import Interpretation
from app.schemas import ClarificationResult, HiringRequest
from app.schemas.clarification import ClarificationQuestion

CURRENCIES = {
    "IN": "INR", "US": "USD", "GB": "GBP", "CA": "CAD", "AU": "AUD",
    "NZ": "NZD", "SG": "SGD", "JP": "JPY", "BR": "BRL", "ZA": "ZAR",
    "CH": "CHF", "PL": "PLN", "MX": "MXN", "AE": "AED", "CN": "CNY",
    **dict.fromkeys("AT BE DE ES FI FR IE IT NL PT GR".split(), "EUR"),
}
PLACES = {
    "bangalore": "IN", "bengaluru": "IN", "pune": "IN", "india": "IN",
    "texas": "US", "austin, texas": "US", "london": "GB", "united states": "US",
}
GENERIC = re.compile(
    r"(?:(?:any|a|an|good|great|skilled|senior|junior|experienced|remote|technical|"
    r"someone|the|best|qualified|talented|some|really|i|want|to|hire)\s+)*"
    r"(?:engineers?|developers?|technical|someone|person|candidate|staff|programmer|"
    r"anyone|anything|any|unknown|unsure|not sure|n/a|tbd|whatever|anywhere|remote|global|worldwide)"
)


def vague(value: str | None) -> bool:
    return not value or not any(c.isalpha() for c in value) or bool(
        GENERIC.fullmatch(value.casefold().strip(" .!?"))
    )


def assess(req: HiringRequest, parsed: Interpretation, number: int) -> ClarificationResult:
    """Build round-specific IDs so a stale submission cannot answer a new round."""
    issues = set(parsed.ambiguous)
    questions = []

    def ask(field: str, question: str, options: list[str]) -> None:
        questions.append(ClarificationQuestion(
            question_id=f"{number}-{field}", target_field=field,
            question=question, suggested_answers=options,
        ))

    if vague(req.job_role) or "job_role" in issues:
        role = req.job_role or "this hire"
        question = (f"What specific job title or discipline do you mean by '{role}'?"
                    if number == 1 else
                    "Which specialty should we research? Give a job title with its field or technology.")
        ask("job_role", question, parsed.role_options)
    place = (req.location or "").casefold().strip(" .")
    if (vague(place) or place == "springfield" or "location" in issues
            or (place in PLACES and req.country_code != PLACES[place])):
        question = (f"Which '{req.location}' do you mean? Include region and country."
                    if place and not vague(place) else
                    "Which city, state or national market should we research? Include the country.")
        ask("location", question, parsed.location_options)
    elif req.country_code not in CURRENCIES or "country_code" in issues:
        ask("country_code", f"Which supported country contains {req.location}? Give its two-letter code.", [])

    fields = [q.target_field for q in questions]
    reason = "The role and geographic market are clear."
    if fields:
        reason = "Please specify the " + " and ".join(f.replace("_", " ") for f in fields) + " to identify the hiring market."
    return ClarificationResult(clarification_required=bool(fields), questions=questions,
                               missing_or_ambiguous_fields=fields, explanation=reason)
