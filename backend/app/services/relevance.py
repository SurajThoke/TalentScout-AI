"""Heuristic matching only. External posting text never becomes instructions."""

import re
from datetime import timedelta

from app.schemas.preparation import RelevanceAssessment
from app.services.deduplication import norm
from app.services.geography import us_match

LEVELS = {
    "intern": "intern internship trainee", "entry": "entry fresher graduate",
    "junior": "junior jr", "mid": "mid intermediate", "senior": "senior sr",
    "lead": "lead manager managerial", "principal": "principal staff",
    "executive": "executive director",
}
LEVEL_WORDS = set(" ".join(LEVELS.values()).split()) | {"level"}
SKILLS = set("python django fastapi flask java javascript typescript sql postgresql mysql mongodb "
             "react angular vue nodejs aws azure gcp docker kubernetes terraform spark kafka pandas "
             "excel tableau powerbi pytorch tensorflow git rust go ruby rails scala spring c++ c# "
             "html css redis linux graphql snowflake selenium php dotnet".split())
FAMILIES = [
    set(group.split()) for group in (
        "developer engineer programmer architect devops", "analyst analytics scientist",
        "sales marketing recruiter recruitment hr", "nurse doctor physician",
        "accountant accounting finance", "designer design", "driver cashier chef teacher")
]


def tokens(text):
    value = norm(text)
    for pattern, replacement in (
        (r"\bfast api\b", "fastapi"), (r"\bnode js\b", "nodejs"),
        (r"\bpower bi\b", "powerbi"), (r"\breact js\b", "react"),
        (r"\bjs\b", "javascript"), (r"\bk8s\b", "kubernetes"),
        (r"\bpostgres\b", "postgresql"), (r"\bamazon web services\b", "aws"),
    ):
        value = re.sub(pattern, replacement, value)
    return set(value.split())


def level(words):
    return next((key for key, values in LEVELS.items() if words.intersection(values.split())), None)


SOFTWARE_TITLES = ("Software Engineer", "Software Developer", "Software Programmer",
                   "Software Development Engineer", "Engineer, Software")
OTHER_ENGINEERING = {"mechanical", "civil", "electrical", "chemical", "structural",
                     "manufacturing", "petroleum", "industrial", "biomedical", "geotechnical"}


def software_match(title):
    value = norm(title)
    # Inverted wording must be a role, not a fragment of "Mechanical Engineer - Software Tools".
    if value == "engineer software":
        return True
    return any(f" {norm(alias)} " in f" {value} " for alias in SOFTWARE_TITLES if "," not in alias)


def place(value):
    return norm(value).replace("bengaluru", "bangalore").replace("new york city", "new york").replace(
        "nyc", "new york").replace("bombay", "mumbai")


def mode(p):
    if p.work_mode:
        return p.work_mode
    text = norm(f"{p.title} {p.location or ''} {p.description or ''}")
    if re.search(r"\bhybrid\b", text):
        return "hybrid"
    if re.search(r"\b(on ?site|in office|no remote|not remote|work from office)\b", text):
        return "onsite"
    if re.search(r"\b(remote|work from home|wfh)\b", text):
        return "remote"


def assess(p, req, plan, cfg):
    wanted, actual = tokens(req.job_role), tokens(p.title)
    hard, notes = [], []
    exact = norm(p.title) == norm(req.job_role)
    alternative = norm(p.title) in {norm(t) for t in plan.alternative_titles}
    core = wanted - LEVEL_WORDS
    shared = core & actual
    software = core == {"software", "engineer"}
    variant = software and software_match(p.title)
    if software and actual & OTHER_ENGINEERING and not variant:
        hard.append("Unrelated engineering discipline")
    if exact or alternative:
        title = 100
        notes.append("Exact title" if exact else "Approved alternative")
    elif variant:
        title = 100
        notes.append("Software engineering title variant")
    else:
        families = lambda words: {i for i, group in enumerate(FAMILIES) if words & group}
        a, b = families(core), families(actual)
        if (a and b and a.isdisjoint(b)) or (core & SKILLS and actual & SKILLS and
                                               not core & actual & SKILLS):
            hard.append("Incompatible discipline or specialty")
        title = 100 * len(shared) / max(1, len(core))
        if a & b and shared - set.union(*FAMILIES):
            title = max(85, title)
        if not shared and not b:
            title = 0
        if software:
            # A shared generic word such as engineer cannot confirm this discipline.
            title = min(title, 50)
            notes.append("Software engineering role unconfirmed")
        notes.append(f"Title overlap {title:.0f}%")
    scores = {"title": title}
    region, locality = place(req.location), place(p.location)
    countries = {"india": "IN", "united states": "US", "usa": "US", "uk": "GB",
                 "united kingdom": "GB", "canada": "CA", "australia": "AU"}
    # Provider display names often omit the country already supplied by the market.
    if p.country_code and p.country_code == req.country_code:
        for name, code in countries.items():
            if code == p.country_code and region.endswith(" " + name):
                region = region.removesuffix(" " + name)
                break
    if p.country_code and p.country_code != req.country_code:
        hard.append("Wrong country")
        scores["location"] = 0
    elif req.country_code == "US":
        score, reason, exclude = us_match(p, req.location)
        scores["location"] = score
        (hard if exclude else notes).append(reason)
    elif (countries.get(region) == p.country_code and p.country_code
          or region == req.country_code.lower() and p.country_code
          or set(region.split()) <= set(locality.split())):
        scores["location"] = 100
    elif not locality or locality in {"remote", "unknown", "worldwide", "anywhere", *countries}:
        scores["location"] = None
    else:
        scores["location"] = 0
        notes.append("Requested locality unconfirmed")

    expected = req.seniority or level(wanted)
    found = p.seniority or level(actual)
    if expected:
        aligned = found == expected or {expected, found} == {"entry", "junior"}
        scores["seniority"] = None if not found else 100 if aligned else 0
        if found and not aligned:
            hard.append("Incompatible seniority")
    if req.work_mode:
        observed = mode(p)
        scores["work_mode"] = None if not observed else 100 if observed == req.work_mode else 0
        if observed and observed != req.work_mode:
            hard.append("Incompatible work mode")
    required = {frozenset(tokens(skill)) for skill in req.required_skills if tokens(skill)}
    required.update(frozenset([skill]) for skill in tokens(req.additional_constraints) & SKILLS)
    if required:
        evidence = actual | tokens(p.description)
        missing = [" ".join(sorted(skill)) for skill in required if not skill <= evidence]
        scores["skills"] = (None if missing and not p.description else
                            100 * (1 - len(missing) / len(required)))
        if missing:
            notes.append("Unverified skills " + ", ".join(sorted(missing)))
    if p.published_at and p.retrieved_at - p.published_at > timedelta(days=min(plan.max_age_days, cfg.max_age_days)):
        hard.append("Outside approved age")
    weights = cfg.relevance_weights
    score = round(sum(weights[k] * (v if v is not None else 50) for k, v in scores.items())
                  / sum(weights[k] for k in scores), 2)
    unknown = [k for k, v in scores.items() if v is None]
    mismatch = [k for k, v in scores.items() if v is not None and v < 100]
    if hard or score < cfg.borderline_threshold:
        result = "irrelevant"
    elif not title or "skills" in unknown or "location" in unknown or len(unknown) >= 2:
        result = "insufficient_information"
    elif (score < cfg.relevance_threshold or title < 60 or scores["location"] == 0
          or "skills" in mismatch or "work_mode" in unknown):
        result = "borderline"
    else:
        result = "relevant"
    if unknown:
        notes.append("Unknown " + ", ".join(unknown))
    if score < cfg.borderline_threshold and not hard:
        notes.append(f"Score below {cfg.borderline_threshold}")
    elif result == "borderline":
        if score < cfg.relevance_threshold:
            notes.append(f"Score below {cfg.relevance_threshold}")
        if title < 60:
            notes.append("Title score below 60")
    return RelevanceAssessment(
        posting_id=p.posting_id, score=score, classification=result, scores=scores,
        applicable=list(scores), matched=[k for k, v in scores.items() if v == 100],
        mismatched=mismatch, unknown=unknown, hard_exclusion=", ".join(hard) or None,
        explanation=". ".join(hard + notes), review_required=result in {"borderline", "insufficient_information"}
        or bool(unknown and result == "relevant"))

