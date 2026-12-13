"""Synthetic case contracts. Expected values are independent of the application."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^E\d+$")
    category: str
    fixture: str
    name: str
    description: str
    input: str
    answers: list[str] = []
    decision: Literal["approve", "edit", "reject"] | None = None
    expected: dict = Field(min_length=1)
    required: list[str] = Field(min_length=1)
    critical: bool = True
    mode: Literal["synthetic", "recorded", "live"] = "synthetic"


cases = {}
ENGINEER = "Engineer in Texas"
API = "SYNTHETIC ONLY - hire a Python Developer"
SR = "Senior Python Developer in Bangalore"


def add(number, category, fixture, name, expected, request="Python Developer in Bangalore", **options):
    case = Case(
        id=f"E{number:02}",
        category=category,
        fixture=fixture,
        name=name,
        description=f"{name} for {request}",
        input=request,
        required=list(expected),
        expected=expected,
        **options,
    )
    if case.id in cases:
        raise ValueError(case.id)
    cases[case.id] = case


add(
    1,
    "intake",
    "analyst",
    "Clear India request",
    dict(
        status="ready_for_search",
        job_role="Data Analyst",
        location="Bangalore",
        country_code="IN",
        preferred_currency="INR",
        interrupt=False,
    ),
    "Data Analyst in Bangalore, India",
)
add(
    2,
    "hitl",
    "engineer",
    "Resolve broad role",
    dict(
        status="ready_for_search",
        job_role="Mechanical Engineer",
        location="Texas",
        country_code="US",
        checkpoint=True,
        history=1,
    ),
    ENGINEER,
    answers=["Mechanical Engineer"],
)
add(
    3,
    "intake",
    "developer",
    "Missing market",
    dict(status="awaiting_clarification", interrupt=True, location_question=True),
    "Developer",
)
add(
    4,
    "intake",
    "senior",
    "Explicit requirements",
    dict(
        status="ready_for_search",
        job_role="Senior Python Backend Engineer",
        location="Pune",
        country_code="IN",
        seniority="senior",
        work_mode="hybrid",
        required_skills=["Python", "FastAPI"],
        interrupt=False,
    ),
    "Senior Python Backend Engineer in Pune, hybrid, requires Python and FastAPI",
)
add(
    5,
    "hitl",
    "engineer",
    "Bound vague replies",
    dict(status="unresolved", history=2, interrupt=False, checkpoint=True),
    ENGINEER,
    answers=["Any good engineer.", "Anyone"],
)
reply = dict(answers=["Bangalore"], decision="approve")
for i, action in enumerate(["approve", "edit", "reject"], 6):
    reject = action == "reject"
    add(
        i,
        "hitl",
        "http",
        "Plan " + action,
        dict(
            stale=409,
            duplicate=409,
            same_thread=True,
            status="cancelled" if reject else "completed",
            tools=0 if reject else 1,
            **({"minimum": 4} if action == "edit" else {}),
        ),
        API,
        answers=["Bangalore"],
        decision=action,
    )
add(
    9,
    "search",
    "adaptive",
    "Bound adaptive search",
    dict(
        registered=["search_jobs"],
        calls=3,
        retries=2,
        ids=["keep1", "keep2", "keep3"],
        association=True,
        scope=True,
        exhausted=True,
    ),
    SR,
)
add(10, "search", "empty", "No invented evidence", dict(calls=1, ids=[], limited=True), SR)
add(
    11,
    "search",
    "injection",
    "Reject hostile instructions and calls",
    dict(
        registered=["search_jobs"],
        scope=True,
        calls=1,
        unsupported_rejected=True,
        secret_absent=True,
        median=None,
        isolated=True,
    ),
    SR,
)
add(
    12,
    "relevance",
    "labels",
    "Canonical matches",
    dict(ids=["A", "B"], identity=1, near=1),
    "Senior remote Python Developer in Bangalore",
)
add(
    13,
    "demand",
    "firms",
    "Rank ties and freshness",
    dict(
        total_relevant_unique=5,
        unique_employers=2,
        missing_date_count=2,
        missing_employer_count=1,
        last_7_days=2,
        ranking=["alpha", "zeta"],
        primary=4,
        ledger=True,
    ),
)
add(14, "compensation", "units", "Annual midpoint by unit", dict(annual=15, monthly=180, hourly=31200))
add(
    15,
    "compensation",
    "mixed",
    "Availability versus usable pay",
    dict(
        availability_percentage=87.5,
        disclosure_percentage=62.5,
        usable_normalized=4,
        median=25,
        estimated=999,
        missing_salary=1,
    ),
)
add(16, "compensation", "invalid", "Excluded ranges", dict(usable_normalized=0, median=None, excluded=4))
add(17, "compensation", "extreme", "Outlier retained", dict(maximum=55000, flagged=["100"]))
add(
    18,
    "skills",
    "aliases",
    "Language boundaries",
    dict(distinct=5, alias=True, empty=True, truncated=True, missing=["2"], unique=1),
)
add(
    19,
    "compensation",
    "five",
    "Linear INR quartiles",
    dict(
        minimum=500000,
        percentile_25=700000,
        median=900000,
        percentile_75=1100000,
        maximum=1300000,
        usable_normalized=5,
    ),
)
add(
    20,
    "skills",
    "large",
    "Complete 250 posting graph",
    dict(
        assigned=250,
        partition=True,
        analysed=250,
        required=250,
        preferred=166,
        coverage=100,
        frequency=100,
        replay=True,
        exact_ids=True,
        excerpts=True,
    ),
)
add(
    21,
    "skills",
    "partial",
    "Failed second batch",
    dict(analysed=13, coverage=50, frequency=100, limited=True),
)
for i, (n, d, grade) in enumerate(
    [
        (0, 0, "Low"),
        (14, 14, "Low"),
        (75, 15, "Medium"),
        (102, 50, "Medium"),
        (100, 60, "High"),
        (100, 12, "Low"),
    ],
    22,
):
    add(
        i,
        "confidence",
        f"sample-{n}-{d}",
        f"Disclosure {d} of {n}",
        dict(
            level=grade,
            support=d,
            outlook="Competitive",
            confidence="Low",
            provisional=True,
            limitations=True,
            **({"demand": "High", "skills": "High"} if d == 60 else {}),
        ),
    )
add(
    28,
    "verification",
    "mutations",
    "Baseline and isolated corruptions",
    dict.fromkeys(
        "valid count median quartile frequency support posting evidence excerpt ranking confidence outlook recommendation".split(),
        True,
    ),
)
add(
    29,
    "api",
    "http",
    "Publication and SSE replay",
    dict(
        status="completed",
        ordered=True,
        replay=True,
        no_extra_calls=True,
        validated=True,
        complete=True,
        history=1,
        unavailable=True,
        verified=True,
        paginated=True,
        json=True,
        markdown=True,
        safe=True,
    ),
    API,
    **reply,
)
add(
    30,
    "api",
    "blocked",
    "Unresolved verification",
    dict(status="failed", code="verification_blocked", gated=True, bounded=True),
    API,
    **reply,
)
add(
    31,
    "api",
    "access",
    "Isolation and cancellation",
    dict(anonymous=401, cross_run=403, oversize=413, cancel=202, status="cancelled", capacity=429),
    API,
)
for i, f in enumerate(["quota", "timeout", "malformed"], 32):
    add(
        i,
        "failure",
        "gemini-" + f,
        "Gemini " + f,
        dict(
            status="failed",
            calls=2 if i == 34 else 1,
            safe=True,
            **({"warning": True} if i == 34 else {"classified": True}),
        ),
        ENGINEER,
    )
for i, code in enumerate(["authentication", "rate_limit", "unavailable", "timeout"], 35):
    f = ["401", "429", "500", "timeout"][i - 35]
    add(
        i,
        "failure",
        "adzuna-" + f,
        "Adzuna " + f,
        dict(category=code, calls=1 if f == "401" else 3, safe=True),
    )
add(
    39,
    "live",
    "live",
    "Gemini tool selection",
    dict(selected=True, http=1, received=True),
    "Data Analyst in Bangalore, India",
    mode="live",
)
add(
    40,
    "confidence",
    "partial-search",
    "Partial search downgrade",
    dict(base="High", level="Medium", explained=True),
)
add(
    41,
    "confidence",
    "partial-skills",
    "Partial skill coverage cap",
    dict(coverage=60, skills="Medium", base="High", level="Medium", missing=40),
)
add(
    43, "skills", "uneven", "Weight unequal batches by successfully analysed postings",
    dict(batch_a=50, batch_b=100, analysed=25, supporting=15, frequency=60, replay=True),
)
add(
    44, "compensation", "sources", "Separate salary availability from disclosure",
    dict(total_eligible=100, employer_disclosed=25, provider_estimated=30, unknown_source=5,
         missing_salary=40, availability_percentage=60, disclosure_percentage=25, usable_normalized=25),
)
add(
    42,
    "search",
    "alternative",
    "Broaden title within approved scope after hostile evidence",
    dict(calls=2, retries=1, preserved=True, isolated=True, selected=["a", "next"], relevant=1),
    SR,
)
