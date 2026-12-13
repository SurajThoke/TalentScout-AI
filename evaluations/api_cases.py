import json
from contextlib import nullcontext
from unittest.mock import patch

from fastapi.testclient import TestClient
from scripts.demo_api import BASE, BODY, synthetic, wait
from app.providers import gemini
from app.providers.adzuna import AdzunaClient
from app.schemas import MarketBrief


def api(case, perf):
    block = patch("app.services.report_generation.assemble", side_effect=ValueError("secret-marker"))
    with (
        synthetic(max_retained_runs=2) as app,
        TestClient(app) as client,
        block if case.fixture == "blocked" else nullcontext(),
        patch.object(gemini, "invoke", wraps=gemini.invoke) as model,
        patch.object(AdzunaClient, "search", autospec=True, side_effect=AdzunaClient.search) as search,
    ):
        info = client.post(BASE, json={"request": case.input}).json()
        path = info["url"]
        auth = {"Authorization": "Bearer " + info["capability"]}

        def get(suffix):
            return client.get(path + suffix, headers=auth)

        def send(suffix, data):
            return client.post(path + suffix, headers=auth, json=data).status_code

        def counts():
            return model.call_count, search.call_count

        wait(client, path, auth)
        if case.fixture == "access":
            other = client.post(BASE, json=BODY).json()
            wait(client, other["url"], {"Authorization": "Bearer " + other["capability"]})
            return dict(
                anonymous=client.get(path).status_code,
                cross_run=client.get(other["url"], headers=auth).status_code,
                oversize=client.post(BASE, json={"request": "X" * 70000}).status_code,
                capacity=client.post(BASE, json=BODY).status_code,
                cancel=send("/cancel", {}),
                status=wait(client, path, auth)["status"],
            )
        run = app.state.manager.runs[path.split("/")[-1]]
        thread = run.thread
        pause = get("/interrupt").json()
        question = pause["payload"]["questions"][0]
        data = dict(
            interrupt_id=pause["interrupt_id"],
            response=[dict(question_id=question["question_id"], answer=case.answers[0])],
        )
        if send("/resume", data) != 202:
            raise ValueError("clarification")
        wait(client, path, auth)
        stale = send("/resume", data)
        pause = get("/interrupt").json()
        decision = dict(approved=case.decision != "reject")
        if case.decision == "edit":
            decision["edited_plan"] = dict(pause["payload"], min_relevant_postings=4)
        reply = dict(interrupt_id=pause["interrupt_id"], response=decision)
        if send("/resume", reply) != 202:
            raise ValueError("approval")
        status = wait(client, path, auth)
        before = counts()
        stream = get("/events")
        frames = stream.text.strip().split("\n\n")
        events = [json.loads(frame.splitlines()[2][6:]) for frame in frames]
        perf.update(
            node_seconds=[
                [e["node_name"], e["duration_seconds"]]
                for e in events
                if e["event_type"] == "node_completed"
            ],
            model_calls=model.call_count,
            tool_calls=search.call_count,
        )
        out = dict(
            status=status["status"],
            same_thread=run.thread == thread,
            stale=stale,
            duplicate=send("/resume", reply),
            tools=search.call_count,
        )
        if case.fixture == "blocked":
            audit = get("/verification").json()
            perf["corrections"] = audit["correction_attempt_count"]
            return dict(
                **out,
                code=status["reason"]["code"],
                bounded=len(audit["history"]) == 2
                and perf["corrections"] == 1
                and any(e["node_name"] == "verification_fallback" for e in events),
                gated=not audit["publication_eligible"]
                and all(
                    get(p).status_code == 409 for p in ("/report", "/export/json", "/export/markdown")
                ),
            )
        if case.decision == "reject":
            return out
        report = get("/report")
        b = MarketBrief.model_validate_json(report.content)
        perf.update(
            method=b.generation.method,
            corrections=b.verification.correction_attempt_count,
            http=sum(x.api_requests for x in b.run_notes.search_attempts),
            retries=b.run_notes.retries,
        )
        replay = client.get(path + "/events", headers={**auth, "Last-Event-ID": "3"})
        page = get("/evidence?limit=1&offset=1").json()
        md = get("/export/markdown").text
        out.update(
            minimum=b.run_notes.search_plan.min_relevant_postings,
            ordered=[e["sequence_number"] for e in events]
            == list(range(1, status["latest_sequence"] + 1)),
            replay=replay.text.strip().split("\n\n") == frames[3:],
            no_extra_calls=counts() == before,
            validated=True,
            history=len(b.run_notes.clarification_history),
            complete=all(
                [
                    b.summary,
                    b.insights.demand,
                    b.insights.compensation,
                    b.insights.skills,
                    b.recommendations.items,
                    b.confidence,
                    b.evidence,
                    b.limitations,
                    b.hiring_outlook,
                    b.run_notes.relevant_postings_analysed == 6,
                    b.run_notes.assumptions,
                ]
            ),
            unavailable=b.compensation.median is None,
            verified=b.verification.publication_eligible
            and get("/verification").json() == report.json()["verification"],
            paginated=page["total"] > 1 and len(page["items"]) == 1,
            json=get("/export/json").json() == report.json(),
            markdown=b.request.job_role in md and f"{b.verification.inspected} inspected" in md,
            safe=all(
                k not in report.text + stream.text + md
                for k in (thread, info["capability"], "hidden-secret")
            ),
        )
        return out
