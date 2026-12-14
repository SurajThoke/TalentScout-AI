"""Generate public examples from scripted graph fixtures, with outbound connections blocked."""
import json
from pathlib import Path
import socket
import sys
from unittest.mock import Mock, patch

from pytest import MonkeyPatch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend/tests")]

from test_search_graph import ai, call, scripted_search
from app.providers import gemini
from app.schemas import SalaryRecord
from app.schemas.market_brief import MarketBrief
from app.services.normalization import normalize
from app.services.report_export import render

SIZE = 16


def extract(prompt):
    data = json.loads(prompt[-1][1])
    for row in data["postings"]:
        description = row.pop("description")
        row.pop("title")
        row.update(status="ok", skills=[])
        for skill, kind in [("Python", "language"), ("SQL", "language"), ("Java", "language"),
                            ("Docker", "devops")]:
            for requirement in ("required", "preferred"):
                excerpt = f"{skill} {requirement}."
                if excerpt in description:
                    row["skills"].append(dict(name=skill, category=kind, requirement=requirement, excerpt=excerpt))
    return dict(parsed=data, raw=None)


def run(texas):
    role = "Software Engineer" if texas else "Data Analyst"
    request = "Engineer in Texas" if texas else "Data Analyst in Bangalore, India"
    market = dict(location="Texas" if texas else "Bangalore", country_code="US" if texas else "IN")
    rows = []
    for i in range(SIZE):
        place = ("Austin, TX", "Dallas, TX", "Houston, TX")[i % 3] if texas else "Bangalore"
        text = "Java required." if texas else "SQL required."
        if i % 4:
            text += " Docker preferred." if texas else " Python preferred."
        if texas and i % 2:
            text += " SQL required."
        low = 80000 + i * 3000 if texas else 500000 + i * 40000
        rows.append(dict(id=f"demo-{i}", title=role, location={"display_name": place},
                         company={"display_name": f"Synthetic Studio {i + 1:02}"},
                         description=text, salary_min=low, salary_max=low + (10000 if texas else 100000),
                         salary_is_predicted="0"))

    def fixture_normalize(raw, country):
        jobs, warnings = normalize(raw, country)
        for job in jobs:
            job.salary = SalaryRecord(minimum=job.salary.minimum, maximum=job.salary.maximum,
                                      currency="USD" if texas else "INR", period="annual",
                                      source="employer-disclosed")
        return jobs, warnings

    with MonkeyPatch.context() as mp:
        svc, model, requests = scripted_search(mp)([], [dict(count=SIZE, results=rows)], approval=True,
            results_per_page=SIZE, target_postings=SIZE, min_relevant_postings=SIZE,
            skills_enabled=True, skill_batch_size=4, reports_enabled=True, report_llm=False)
        model.invoke.side_effect = [
            dict(parsed=dict(job_role="Engineer" if texas else role,
                             ambiguous=["job_role"] if texas else [], **market), raw=None),
            dict(parsed=dict(primary_title=role, alternative_titles=[], strategy="Search the approved title."), raw=None),
            ai(call("demo", keyword=role, results_per_page=SIZE, **market)),
        ]
        worker = Mock()
        worker.with_structured_output.return_value = worker
        worker.invoke.side_effect = extract
        mp.setattr(gemini, "create_model", lambda cfg, **kw: worker if kw else model)
        mp.setattr("app.tools.jobs_search.normalize", fixture_normalize)
        initial = svc.start("SYNTHETIC ONLY - " + request)
        thread = initial["thread_id"]
        if texas:
            pending = svc.pending(thread)
            assert pending["interrupt_type"] == "clarification" and svc.snapshot(thread).next == ("clarify",)
            question = pending["payload"]["questions"][0]
            assert question["target_field"] == "job_role"
            svc.resume(thread, [dict(question_id=question["question_id"], answer=role)])
        assert svc.pending(thread)["interrupt_type"] == "plan_approval" and not requests
        final = svc.resume(thread, {"approved": True})
        assert final["thread_id"] == thread and final["run_id"] == initial["run_id"]
        assert len(requests) == 1 and not svc.pending(thread)
        assert final["publication_eligible"], (final["status"], final["errors"])
        exports = final["report_exports"]
        brief = MarketBrief.model_validate_json(exports["json"])
        assert exports == render(brief) and "SYNTHETIC ONLY" in exports["md"]
        assert brief.request.job_role == role and brief.run_notes.approval.approved
        assert brief.skills.successfully_analysed == SIZE and brief.skills.frequencies
        assert brief.compensation.usable_normalized == SIZE and brief.evidence and brief.limitations
        exchanges = brief.run_notes.clarification_history
        assert len(exchanges) == int(texas)
        files = {"market_brief." + ext: value for ext, value in exports.items()}
        if texas:
            assert exchanges[0].resolved and exchanges[0].answers[0].answer == role
            files["clarification.json"] = json.dumps(dict(
                synthetic=True, report_id=brief.report_id, original_request=brief.run_notes.original_request,
                clarification_history=[x.model_dump(mode="json") for x in exchanges],
                resolved_role=role), indent=2, ensure_ascii=False) + "\n"
        print(role, worker.invoke.call_count, "batches,", brief.verification.inspected, "checks")
        return files


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("Offline only")) as connect:
        results = {"clear_request": run(False), "ambiguous_request": run(True)}
        connect.assert_not_called()
    for scenario, files in results.items():
        folder = ROOT / "samples/public" / scenario
        folder.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (folder / name).write_text(content, encoding="utf-8", newline="\n")
