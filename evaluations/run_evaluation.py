"""Explicit opt-in only. Never serialize prompts, raw exceptions or provider data."""

import argparse
from collections import Counter
from contextlib import nullcontext
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
from time import perf_counter
import traceback
from unittest.mock import patch

from cases import cases

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BACK = ROOT / "backend"
sys.path[:0] = [str(BACK), str(BACK / "tests")]


def execute(case, fn, blocked):
    start = perf_counter()
    perf, checks = {}, {}
    reason = None
    try:
        values = fn(case, perf)
        for key in case.required:
            actual, expected = values.get(key), case.expected[key]
            checks[key] = dict(
                expected=expected,
                actual=actual,
                passed=key in values
                and actual == expected
                and isinstance(actual, bool) == isinstance(expected, bool),
            )
        failed = [k for k, v in checks.items() if not v["passed"]]
        status = "failed" if failed else "passed"
        if failed:
            reason = "Mismatch in " + ", ".join(failed)
    except blocked as exc:
        status, reason = "blocked", str(exc)
    except Exception as exc:
        status = "failed"
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        reason = f"{type(exc).__name__} at {Path(frame.filename).name} line {frame.lineno}"
        if case.mode == "synthetic":
            traceback.print_exc()
    print(case.id, status, reason or "", flush=True)
    return dict(
        **case.model_dump(),
        status=status,
        assertions=checks,
        seconds=perf_counter() - start,
        failure=reason,
        performance=perf,
        warnings=perf.pop("warnings", []),
    )


def rate(n, d):
    return dict(numerator=n, denominator=d, rate=n / d if d else None)


def summary(rows):
    counts = Counter(r["status"] for r in rows)
    executed = counts["passed"] + counts["failed"]
    return dict(
        total=len(rows),
        executed=executed,
        **{k: counts[k] for k in ("passed", "failed", "blocked", "skipped")},
        critical_failures=sum(r["critical"] and r["status"] == "failed" for r in rows),
        pass_rate=rate(counts["passed"], executed),
    )


def metrics(rows):
    nums, detected, fp = [], [], []
    tp = predicted = labels = 0
    for r in rows:
        for key, v in r["assertions"].items():
            if type(v["expected"]) in (int, float) and r["category"] in {
                "compensation",
                "demand",
                "skills",
                "confidence",
            }:
                nums.append(v["passed"])
            if r["fixture"] == "mutations":
                if key == "valid":
                    fp.append(not v["actual"])
                else:
                    detected.append(v["passed"])
            if r["fixture"] == "labels" and key == "ids":
                a, b = set(v["expected"]), set(v["actual"] or [])
                tp += len(a & b)
                predicted += len(b)
                labels += len(a)
    return dict(
        numerical=rate(sum(nums), len(nums)),
        detection=rate(sum(detected), len(detected)),
        false_positive=rate(sum(fp), len(fp)),
        precision=rate(tp, predicted),
        recall=rate(tp, labels),
        f1=rate(2 * tp, predicted + labels),
    )


def report(args, rows, seconds, external_attempts):
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True
        ).stdout.strip()
        if subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True).stdout:
            revision += " (working tree changes)"
    except FileNotFoundError:
        revision = ""
    categories = {
        k: summary([r for r in rows if r["category"] == k])
        for k in sorted({r["category"] for r in rows})
    }
    mode = "live" if args.live_smoke else "synthetic"
    browser = None
    if args.browser:
        raw = args.browser_snapshot
        stats = raw["stats"]
        browser = {
            k: stats[k] for k in ("expected", "unexpected", "skipped", "flaky", "duration", "startTime")
        }
        browser["status"] = (
            "passed"
            if stats["expected"]
            and not raw["errors"]
            and not any(stats[k] for k in ("unexpected", "flaky", "skipped"))
            else "incomplete or failed"
        )
    limitations = (
        "Synthetic fixtures and scripted model outputs only. No market or live model inference. "
        if args.offline
        else "Small live smoke only. "
    ) + (
        "Missing measurements are unavailable. Timings include local overhead. "
        "Metrics apply only to listed cases. Browser stats require a separate Playwright run."
    )
    command = "python evaluations/run_evaluation.py " + " ".join(sys.argv[1:])
    data = dict(
        timestamp=datetime.now(timezone.utc).isoformat(),
        revision=revision or None,
        mode=mode,
        python=platform.python_version(),
        os=platform.system(),
        seconds=seconds,
        blocked_external_connections=external_attempts,
        command=command,
        summary=summary(rows),
        categories=categories,
        metrics=metrics(rows),
        browser=browser,
        limitations=limitations,
        results=rows,
    )
    out = args.output
    out.mkdir(exist_ok=True, parents=True)
    stem = "live" if args.live_smoke else "filtered" if args.case or args.category else "evaluation"
    (out / (stem + "_results.json")).write_text(json.dumps(data, indent=2), encoding="utf8")
    lines = [
        f"# TalentScout evaluation ({mode})",
        "",
        limitations,
        "",
        data["timestamp"],
        f"Git {revision} · Python {data['python']} · {data['os']} · {seconds:.3f} s",
        *([f"External socket attempts blocked during scenarios · {external_attempts}"] if args.offline else []),
        "",
        f"`{command}`",
        "",
        "|Category|Total|Passed|Failed|Blocked|Skipped|Critical failures|",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, s in [("All", data["summary"]), *categories.items()]:
        lines.append(
            f"|{name}|{s['total']}|{s['passed']}|{s['failed']}|{s['blocked']}|{s['skipped']}|{s['critical_failures']}|"
        )
    lines += ["", f"Browser suite · {browser or 'unavailable'}", ""]
    rates = {
        name + "_pass_rate": categories[name]["pass_rate"]
        for name in ("hitl", "api")
        if name in categories
    }
    for k, m in dict(pass_rate=data["summary"]["pass_rate"], **rates, **data["metrics"]).items():
        lines.append(
            f"- {k} · {m['numerator']}/{m['denominator']} "
            + (f"({m['rate']:.2%})" if m["denominator"] else "(unavailable)")
        )
    for r in rows:
        lines += [
            "",
            f"## {r['id']} {r['name']} · {r['status']} · {r['seconds']:.3f} s",
            "",
            r["failure"] or "",
            *r["warnings"],
            "",
            "```json",
            json.dumps(r["performance"], indent=2),
            "```",
            "",
            "|Check|Expected|Actual|Pass|",
            "|---|---|---|---|",
        ]
        for k, v in r["assertions"].items():
            lines.append(f"|{k}|{v['expected']}|{v['actual']}|{v['passed']}|")
    (out / (stem + "_report.md")).write_text("\n".join(lines) + "\n", encoding="utf8")
    print(data["summary"])


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--live-smoke", action="store_true")
    parser.add_argument("--category")
    parser.add_argument("--case")
    parser.add_argument("--browser", type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "reports")
    args = parser.parse_args()
    if args.browser:
        try:
            args.browser_snapshot = json.loads(args.browser.read_text(encoding="utf8"))
            stats = args.browser_snapshot["stats"]
            if not all(
                k in stats
                for k in ("expected", "unexpected", "skipped", "flaky", "duration", "startTime")
            ):
                parser.error("Incomplete Playwright statistics")
            if "errors" not in args.browser_snapshot:
                parser.error("Missing Playwright errors field")
        except (OSError, ValueError, KeyError, TypeError):
            parser.error("Supply a completed Playwright JSON report or omit --browser")
    selected = [
        c
        for c in cases.values()
        if c.mode == ("live" if args.live_smoke else "synthetic")
        and (not args.category or args.category == c.category)
        and (not args.case or args.case == c.id)
    ]
    if not selected:
        parser.error("No matching cases")
    from app.config import Settings

    if args.offline:
        Settings.model_config["env_file"] = None
        for name, field in Settings.model_fields.items():
            alias = field.validation_alias
            for key in [name, *getattr(alias, "choices", [alias])]:
                if isinstance(key, str):
                    os.environ.pop(key.upper(), None)
                    os.environ.pop(key, None)
        os.environ["LANGSMITH_TRACING"] = "false"
        os.environ["LANGCHAIN_TRACING_V2"] = "false"
    from analytics_cases import financial, skill, confidence, relevance
    from graph_cases import intake, provider, retrieval, corruption, live, Blocked
    from api_cases import api

    handlers = dict(
        intake=intake,
        hitl=intake,
        search=retrieval,
        relevance=relevance,
        demand=financial,
        compensation=financial,
        skills=skill,
        confidence=confidence,
        verification=corruption,
        api=api,
        failure=provider,
        live=live,
    )
    start = perf_counter()
    connect = socket.socket.connect
    external_attempts = 0

    def local_only(sock, address):
        nonlocal external_attempts
        if not isinstance(address, tuple) or address[0] not in ("127.0.0.1", "::1"):
            external_attempts += 1
            raise RuntimeError("External connection in offline mode")
        return connect(sock, address)

    with patch.object(socket.socket, "connect", local_only) if args.offline else nullcontext():
        rows = [execute(c, api if c.decision else handlers[c.category], Blocked) for c in selected]
    report(args, rows, perf_counter() - start, external_attempts if args.offline else None)
    return int(bool(external_attempts) or any(r["critical"] and r["status"] != "passed" for r in rows))


if __name__ == "__main__":
    sys.exit(main())
