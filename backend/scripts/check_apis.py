"""Opt-in live checks. Run from backend with python scripts/check_apis.py."""

import argparse
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

from langchain_core.tools import tool
from pydantic import BaseModel, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings
from app.providers import llm
from app.providers.adzuna import AdzunaClient
from app.providers.errors import ProviderError, ProviderResponseError


class Intent(BaseModel, strict=True):
    role: str
    location: str
    clarification_required: bool


@tool
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


def check_tool(message) -> None:
    """Only execute a single verified addition call."""
    calls = message.tool_calls
    if len(calls) != 1 or calls[0]["name"] != add.name:
        raise ProviderResponseError("Expected one add tool call.")
    args = calls[0]["args"]
    if (set(args) != {"a", "b"} or any(type(v) is not int for v in args.values())
            or sorted(args.values()) != [17, 25] or add.invoke(args) != 42):
        raise ProviderResponseError("Incorrect tool arguments or sum.")


def generation(cfg, model, kind: str) -> tuple[str, str]:
    if kind == "text":
        value, usage = llm.invoke(cfg, model, "Reply with OK.")
        if not value.text.strip():
            raise ProviderResponseError("Empty text response.")
    elif kind == "structured":
        bound = model.with_structured_output(Intent, include_raw=True, method="json_schema")
        value, usage = llm.invoke(cfg,
            bound, "Extract role and location. Clarification is required only if either "
            "is missing. Input: Data Analyst, Bangalore."
        )
        if (not isinstance(value, Intent) or value.role.strip().lower() != "data analyst"
                or value.location.strip().lower() != "bangalore" or value.clarification_required):
            raise ProviderResponseError("Unexpected structured intent.")
    else:
        value, usage = llm.invoke(cfg, model.bind_tools([add]), "Use add to calculate 17 + 25.")
        check_tool(value)
    tokens = " ".join(f"{k}={v}" for k, v in (usage or {}).items()
                      if k in {"input_tokens", "output_tokens", "total_tokens"} and type(v) is int)
    return "PASS", tokens


def search(client: AdzunaClient, role: str, city: str, country: str) -> tuple[str, str]:
    result = client.search(role, city, country, results_per_page=5)
    jobs = result.results
    info = f"HTTP success | returned={len(jobs)}"
    if result.count is not None:
        info += f" total={result.count}"
    if not jobs:
        return "WARNING", info + " | empty coverage, availability unknown"
    for label, field in [("IDs", "id"), ("URLs", "redirect_url"), ("descriptions", "description")]:
        info += f" {label}={sum(bool(j.get(field)) for j in jobs)}"
    salaries = sum(any(j.get(k) is not None for k in ("salary_min", "salary_max")) for j in jobs)
    return ("PASS" if salaries else "WARNING"), info + f" salary={salaries}"


def report(label: str, test: Callable[[], tuple[str, str]]) -> str:
    start = perf_counter()
    try:
        status, detail = test()
    except ProviderError as exc:
        status, detail = "FAIL", f"{exc.category} | {exc}"
    except Exception:
        status, detail = "FAIL", "Unexpected client error. Verify installed dependencies."
    print(f"{status:7} {label} | {perf_counter()-start:.2f}s | {detail}", flush=True)
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gemini", "groq", "adzuna", "all"):
        parser.add_argument("--" + name, action="store_true")
    args = parser.parse_args()
    if not any(vars(args).values()):
        parser.error("Select --gemini, --groq, --adzuna or --all")
    logging.disable(logging.CRITICAL)
    try:
        cfg = Settings()
    except ValidationError as exc:
        fields = ", ".join(str(e["loc"][0]) for e in exc.errors(include_input=False))
        print("FAIL configuration. Check", fields)
        return 1
    statuses = []
    for provider in ("gemini", "groq"):
        if not (getattr(args, provider) or (args.all and provider == cfg.llm_provider)):
            continue
        selected = cfg.model_copy(update={"llm_provider": provider})
        print(provider, "| model", selected.llm_model or "unset")
        try:
            model = llm.create_model(selected)
        except ProviderError as exc:
            print("FAIL", provider, "initialization |", exc)
            print("SKIPPED A text, B structured, C tool")
            statuses.append("FAIL")
        else:
            for letter, kind in zip("ABC", ("text", "structured", "tool")):
                statuses.append(report(f"{letter} {provider} {kind}", lambda: generation(selected, model, kind)))

    if args.adzuna or args.all:
        with AdzunaClient(cfg) as client:
            for letter, role, city, code in [
                ("D", "Data Analyst", "Bangalore", "in"),
                ("E", "Software Engineer", "Austin, Texas", "us"),
            ]:
                statuses.append(report(f"{letter} Adzuna HTTP {role} / {city} ({code})",
                                       lambda: search(client, role, city, code)))
    else:
        print("SKIPPED Adzuna")
    overall = next(s for s in ("FAIL", "WARNING", "PASS") if s in statuses)
    print(overall, "overall readiness for selected providers")
    return int(overall == "FAIL")


if __name__ == "__main__":
    sys.exit(main())
