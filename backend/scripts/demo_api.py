"""Offline only. Real FastAPI, LangGraph and verification with synthetic providers."""
from contextlib import contextmanager
import json
from time import monotonic, sleep
from unittest.mock import Mock, patch

import httpx
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app.config import Settings
from app.main import create_app
from scripts.test_agent import synthetic_response

BASE = "/api/v1/runs"
BODY = {"request": "SYNTHETIC ONLY - hire a Python Developer"}
ROLE = "Python Developer"


@contextmanager
def synthetic(**options):
    cfg = Settings(_env_file=None, google_api_key=None, adzuna_app_id="demo", adzuna_app_key="demo",
                   require_plan_approval=True, report_llm=False, target_postings=6,
                   results_per_page=6, min_relevant_postings=3, **options)

    def model(settings, **kwargs):
        obj = Mock()
        obj.bind_tools.return_value = obj
        if kwargs:
            obj.with_structured_output.return_value = obj
            obj.invoke.side_effect = synthetic_response
        else:
            def structured(schema, **kw):
                parsed = (dict(job_role=ROLE, location=None, country_code=None, ambiguous=[])
                          if schema.__name__ == "Interpretation" else
                          dict(primary_title=ROLE, alternative_titles=[], strategy="Search exact role."))
                return Mock(invoke=Mock(return_value=dict(parsed=parsed, raw=None)))

            obj.with_structured_output.side_effect = structured
            obj.invoke.return_value = AIMessage(content="", tool_calls=[dict(
                name="search_jobs", id="demo", args=dict(keyword=ROLE, page=1, results_per_page=6,
                    max_age_days=30, location="Bangalore", country_code="IN"))])
        return obj

    def page(transport, request):
        assert request.url.host == "api.adzuna.com"
        rows = [dict(id=str(i), title=ROLE, location={"display_name": "Bengaluru"},
                     company={"display_name": f"Synthetic {i}"}, description="JavaScript required.",
                     redirect_url=f"https://example.org/jobs/{i}?app_key=hidden-secret")
                for i in range(6)]
        return httpx.Response(200, json={"results": rows, "count": 6}, request=request)

    with patch("app.providers.gemini.create_model", side_effect=model), patch.object(
            httpx.HTTPTransport, "handle_request", page):
        yield create_app(cfg)


def start(client, **kwargs):
    response = client.post(BASE, json=BODY, **kwargs)
    assert response.status_code == 202, response.text
    data = response.json()
    return data["url"], {"Authorization": "Bearer " + data["capability"]}


def wait(client, path, headers):
    deadline = monotonic() + 15
    while monotonic() < deadline:
        status = client.get(path, headers=headers).json()
        if status["status"] not in ("running", "cancelling"):
            return status
        sleep(.02)
    raise TimeoutError("Graph still running")


def answer(client, path, headers, edit=False):
    pause = client.get(path + "/interrupt", headers=headers).json()
    if pause["interrupt_type"] == "clarification":
        reply = [{"question_id": pause["payload"]["questions"][0]["question_id"], "answer": "Bangalore"}]
    else:
        reply = {"approved": True}
        if edit:
            reply["edited_plan"] = dict(pause["payload"], min_relevant_postings=4)
    data = dict(interrupt_id=pause["interrupt_id"], response=reply)
    result = client.post(path + "/resume", headers=headers, json=data)
    assert result.status_code == 202, result.text
    return data


def demo():
    print("OFFLINE SYNTHETIC ONLY - no market data")
    with synthetic() as app, TestClient(app) as client:
        path, headers = start(client)
        for expected in ("awaiting_clarification", "awaiting_plan_approval", "completed"):
            snapshot = wait(client, path, headers)
            print(snapshot["status"], snapshot["latest_sequence"])
            assert snapshot["status"] == expected, snapshot
            if expected != "completed":
                answer(client, path, headers)
        events = client.get(path + "/events", headers=headers).text
        rows = [json.loads(line[6:]) for line in events.splitlines() if line.startswith("data: ")]
        assert rows[-1]["event_type"] == "run_completed"
        report = client.get(path + "/report", headers=headers).raise_for_status().json()
        download = client.get(path + "/export/json", headers=headers).raise_for_status()
        md = client.get(path + "/export/markdown", headers=headers).raise_for_status()
        assert report == download.json() and report["verification"]["publication_eligible"]
        print(len(rows), "events,", report["verification"]["inspected"], "claims inspected,",
              len(download.content), "JSON bytes,", len(md.content), "Markdown bytes")


if __name__ == "__main__":
    demo()
