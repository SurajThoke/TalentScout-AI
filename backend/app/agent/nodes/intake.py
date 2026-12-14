"""Intake, answer interpretation and safe provider failure handling."""

import re
from time import perf_counter

from pydantic import ValidationError

from app.agent.policy import CURRENCIES, PLACES, assess, vague
from app.agent.prompts import Interpretation, prompt
from app.agent.state import AgentState
from app.config import Settings
from app.providers import llm
from app.providers.errors import ProviderError, ProviderResponseError
from app.schemas import AgentExecutionEvent, HiringRequest, ProviderUsage
from app.schemas.common import RunStatus


def events(state: AgentState, node: str, *entries: tuple[str, str],
           started: float | None = None) -> list[AgentExecutionEvent]:
    """Sequence slots are stable across replay of the same checkpoint."""
    return [
        AgentExecutionEvent(
            run_id=state["run_id"], thread_id=state["thread_id"],
            sequence_number=len(state["execution_events"]) + index,
            node_name=node, event_type=kind, message=message,
            duration_seconds=perf_counter() - started if started is not None else None,
        )
        for index, (kind, message) in enumerate(entries, 1)
    ]


def direct(answers: dict[str, str]) -> bool:
    """Only bypass interpretation for simple titles, known places and codes."""
    for field, value in answers.items():
        if vague(value):
            continue
        if field == "job_role" and re.fullmatch(
            r"[\w+#.-]+(?: [\w+#.-]+){0,2} (?:engineer|analyst|developer|designer|scientist|manager)",
            value, re.I
        ) and not re.search(
            r"\b(any|some|or|either|whatever|good|not|maybe|a|an|the|random|general|"
            r"just|unsure|great|best|anyone|only|prefer|need|want)\b", value, re.I
        ):
            continue
        if field == "location" and value.casefold() in PLACES:
            continue
        if field == "country_code" and value.upper() in CURRENCIES:
            continue
        return False
    return True


def parse_direct(answers: dict[str, str]) -> Interpretation | None:
    """Recognize simple answers and experience requirements ending in a known market."""
    fields = answers.copy()
    match = re.fullmatch(
        r"(?:with\s+)?(?P<skills>.+?\s+experience|experience\s+with\s+.+?)"
        r"\s+in\s+(?P<place>[^.!?]+)[.!?]?",
        fields.get("location", ""), re.I,
    )
    constraints = None
    if match and match["place"].casefold() in PLACES:
        constraints = match["skills"]
        fields["location"] = match["place"]
    if not fields or not direct(fields):
        return None
    return Interpretation.model_validate({
        "job_role": None, "location": None, "country_code": None, "ambiguous": [],
        "additional_constraints": constraints,
        **{k: v for k, v in fields.items() if not vague(v)},
    })


def interpret(settings: Settings, data: dict, usage: dict, warnings: list) -> Interpretation:
    """The graph owns one format correction. Disable nested SDK retries."""
    model = llm.create_model(settings.model_copy(update={"llm_max_retries": 0}))
    try:
        bound = model.with_structured_output(Interpretation, include_raw=True, method="json_schema")
    except Exception:
        raise ProviderResponseError() from None
    message = prompt(data)
    for attempt in range(2):
        started = perf_counter()
        tokens = None
        try:
            result, tokens = llm.invoke(settings, bound, message)
            return Interpretation.model_validate(result)
        except (ValidationError, ProviderResponseError):
            if attempt:
                raise ProviderResponseError() from None
            warnings.append("Invalid structured response. Requested one correction.")
            message += "\nCorrect the format. Include job_role, location, country_code and ambiguous."
        finally:
            usage[str(len(usage) + 1)] = ProviderUsage(
                provider=settings.llm_provider, model_name=settings.llm_model, api_requests=1,
                duration_seconds=perf_counter() - started,
                **{k: (tokens or {}).get(k) for k in ("input_tokens", "output_tokens", "total_tokens")}
            )
    raise ProviderResponseError()


def merge(state: AgentState, answers: dict, parsed: Interpretation) -> HiringRequest:
    """Only pending targets can replace confirmed values. Geography is a pair."""
    if not answers:
        fields = parsed.model_dump(include=set(HiringRequest.model_fields))
        fields["original_request"] = state["original_input"]
    else:
        fields = state["hiring_request"].model_dump()
        if "location" in answers:
            fields["country_code"] = parsed.country_code
        for key in answers:
            fields[key] = getattr(parsed, key)
        extra = parsed.additional_constraints
        existing = fields["additional_constraints"] or ""
        if extra and extra.casefold() not in existing.casefold() and any(
            extra.casefold() in " ".join(value.split()).casefold() for value in answers.values()
        ):
            fields["additional_constraints"] = f"{existing}; {extra}" if existing else extra

    wording = " ".join(answers.values()) if answers else state["original_input"]
    previous_skills = fields["required_skills"] if answers else []
    fields["required_skills"] = list(dict.fromkeys([
        *previous_skills, *(skill for skill in parsed.required_skills if skill.casefold() in wording.casefold())
    ]))
    source = answers or {"location": state["original_input"], "job_role": state["original_input"]}
    if "location" in answers and "location" not in parsed.corrections:
        previous = state["hiring_request"].location
        if previous and not vague(previous) and fields["location"]:
            # A region supplied to disambiguate a city must not replace that city.
            region = answers["location"]
            if previous.casefold() not in region.casefold():
                combined = f"{previous}, {region}"
                source = {**answers, "location": combined}
                if fields["location"].casefold() == region.casefold():
                    fields["location"] = combined
    for key in ("job_role", "location"):
        if key in source and fields[key]:
            wording = " ".join(source[key].casefold().split())
            if fields[key].casefold() not in wording or vague(source[key]):
                fields[key] = None
    place = (fields["location"] or "").casefold()
    if place in PLACES and not fields["country_code"]:
        fields["country_code"] = PLACES[place]
    return HiringRequest.model_validate(fields)


def evaluate(state: AgentState, *, settings: Settings) -> dict:
    """Share the validation boundary between intake and reassessment."""
    started = perf_counter()
    history = state["clarification_history"]
    node = "reassess" if history else "intake"
    usage = dict(state["provider_usage"])
    warnings = []
    answers = {}
    data = {"request": state["original_input"]}
    if history:
        exchange = history[-1]
        targets = {q.question_id: q.target_field for q in exchange.questions}
        answers = {targets[a.question_id]: a.answer for a in exchange.answers}
        data.update(current=state["hiring_request"].model_dump(mode="json"), answers=answers)
    try:
        parsed = parse_direct(answers)
        if parsed is None:
            parsed = interpret(settings, data, usage, warnings)
            if history:
                wording = " ".join(answers.values())
                for key in parsed.corrections:
                    replacement = getattr(parsed, key)
                    if replacement and replacement.casefold() in wording.casefold():
                        answers.setdefault(key, wording)
                relevant = set(answers)
                if "location" in relevant:
                    relevant.add("country_code")
                parsed.ambiguous = [key for key in parsed.ambiguous if key in relevant]
        req = merge(state, answers, parsed)
        if not history and state["hiring_request"]:
            explicit = state["hiring_request"].model_dump(exclude_none=True, exclude_defaults=True)
            if "location" in explicit and "country_code" not in explicit:
                explicit["country_code"] = PLACES.get(explicit["location"].casefold(), req.country_code)
            req = HiringRequest.model_validate({**req.model_dump(), **explicit})
            parsed.ambiguous = [k for k in parsed.ambiguous if k not in explicit]
        result = assess(req, parsed, state["clarification_round"] + 1)
    except (ProviderError, ValidationError) as exc:
        error = type(exc).message if isinstance(exc, ProviderError) else ProviderResponseError.message
        return dict(status=RunStatus.FAILED, errors=[error], warnings=warnings,
                    provider_usage=usage, execution_events=events(
                        state, node, ("run_failed", error), started=started))

    if history:
        history = [*history[:-1], exchange.model_copy(update={"resolved": not result.clarification_required})]
    entry = ("request_reassessed", "Request reassessed.") if history else ("node_completed", "Intake completed.")
    entries = [entry]
    if result.clarification_required:
        entries.append(("ambiguity_detected", result.explanation))
    return dict(hiring_request=req, clarification_assessment=result, clarification_history=history,
                provider_usage=usage, warnings=warnings,
                execution_events=events(state, node, *entries, started=started))
