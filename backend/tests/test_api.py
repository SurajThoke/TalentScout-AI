"""Real graph, synthetic providers. Only the streaming test opens a loopback socket."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import socket
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import patch
from urllib.request import Request, urlopen

from fastapi.testclient import TestClient
import pytest
import uvicorn

from app.providers.errors import ProviderAuthenticationError, ProviderRateLimitError, ProviderTimeoutError
from app.services.agent import config
from scripts.demo_api import BASE, BODY, start, answer, synthetic, wait


@pytest.fixture
def client():
    with synthetic() as app, TestClient(app) as client:
        yield client


def test_inputs_and_access(client):
    for body in ({}, {"request": " "}, {"request": "X"*4001}, dict(BODY, max_tool_calls=999),
                 dict(BODY, currency="!"), dict(BODY, synthetic=True)):
        assert client.post(BASE, json=body).status_code == 422
    assert client.post(BASE, json={"request": "A"*70000}).status_code == 413
    headers = {"Idempotency-Key": "retry"}
    assert client.post(BASE, json=BODY, headers=headers).status_code == 422
    headers["X-Client-Session"] = "x"*32
    path, auth = start(client, headers=headers)
    assert start(client, headers=headers) == (path, auth)
    assert client.post(BASE, headers=headers, json={"request": "different"}).status_code == 409
    other, wrong = start(client, headers=dict(headers, **{"X-Client-Session": "y"*32}))
    assert path != other
    for suffix in ("", "/events", "/interrupt", "/report", "/verification", "/evidence",
                   "/export/json", "/export/markdown"):
        assert client.get(path+suffix).status_code == 401
        assert client.get(path+suffix, headers=wrong).status_code == 403
    assert client.get(BASE+"/unknown", headers=auth).status_code == 404
    assert client.post(path+"/cancel", headers=wrong).status_code == 403
    assert client.get(path+"/report", headers=auth).status_code == 409
    for origin, expected in [("http://localhost:5173", 200), ("https://example.org", 400)]:
        assert client.options(BASE, headers={"Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Last-Event-ID"}).status_code == expected
    assert "/api/v1/runs/{run_id}/report" in client.get("/openapi.json").json()["paths"]


def test_full_flow_and_race(client):
    path, auth = start(client)
    assert wait(client, path, auth)["status"] == "awaiting_clarification"
    run = client.app.state.manager.runs[path.split("/")[-1]]
    thread = run.thread
    pending = client.get(path+"/interrupt", headers=auth).json()
    assert "thread_id" not in pending and pending["payload"]["questions"][0]["required"]

    def resume(data):
        return client.post(path+"/resume", headers=auth, json=data).status_code

    data = dict(interrupt_id=pending["interrupt_id"], response=[])
    assert resume(data) == 422
    assert resume(dict(data, response=[dict(question_id="wrong", answer="Bangalore")])) == 422
    data["response"] = [dict(question_id=pending["payload"]["questions"][0]["question_id"], answer="Bangalore")]
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(resume, [data, data])) == [202, 409]
    assert wait(client, path, auth)["status"] == "awaiting_plan_approval"
    assert resume(data) == 409
    pause = client.get(path+"/interrupt", headers=auth).json()
    assert resume(dict(interrupt_id=pause["interrupt_id"], response=dict(
        approved=True, edited_plan=dict(pause["payload"], location="Pune")))) == 422
    reply = answer(client, path, auth, edit=True)
    snapshot = wait(client, path, auth)
    assert snapshot["status"] == "completed" and snapshot["report_available"]
    assert snapshot["batch_attempts_finished"] and snapshot["collected"] == 6
    assert thread == run.thread and run.task is None and resume(reply) == 409
    assert client.post(path+"/cancel", headers=auth).status_code == 409
    report = client.get(path+"/report", headers=auth)
    assert "hidden-secret" not in report.text and thread not in report.text
    brief = report.json()
    assert brief["run_notes"]["search_plan"]["min_relevant_postings"] == 4
    assert len(brief["run_notes"]["clarification_history"]) == 1
    audit = client.get(path+"/verification", headers=auth).json()
    assert audit == brief["verification"] and audit["publication_eligible"]
    page = client.get(path+"/evidence?limit=1&offset=1", headers=auth).json()
    assert page["total"] > 1 and len(page["items"]) == 1
    item = page["items"][0]
    assert client.get(path+"/evidence", params={"evidence_id": item["evidence_id"]},
                      headers=auth).json()["items"] == [item]
    assert client.get(path+"/evidence?limit=101", headers=auth).status_code == 422
    for ext, mime in [("json", "application/json"), ("markdown", "text/markdown")]:
        resp = client.get(path+"/export/"+ext+"?path=../../unsafe", headers=auth)
        assert resp.headers["content-type"].startswith(mime)
        assert ".." not in resp.headers["content-disposition"] and "/" not in resp.headers["content-disposition"]
        if ext == "json":
            assert resp.json() == brief
        else:
            assert "Python Developer" in resp.text
    stream = client.get(path+"/events", headers=auth)
    assert stream.headers["content-type"].startswith("text/event-stream")
    assert auth["Authorization"][7:] not in stream.text and thread not in stream.text
    frames = stream.text.strip().split("\n\n")
    for seq, frame in enumerate(frames, 1):
        id_line, event, payload = frame.splitlines()
        row = json.loads(payload[6:])
        assert id_line == f"id: {seq}" and row["sequence_number"] == seq
        assert event == "event: " + row["event_type"] and row["run_id"] == run.run_id
    assert row["event_type"] == "run_completed" and len(frames) == snapshot["latest_sequence"]
    replay = client.get(path+"/events", headers={**auth, "Last-Event-ID": "3"})
    assert replay.text.strip().split("\n\n") == frames[3:]
    assert run.sequence == len(frames)
    run.state["final_brief"].verification.critical_count = 1
    for suffix in ("/report", "/export/json", "/export/markdown"):
        assert client.get(path+suffix, headers=auth).status_code == 409


def test_failed_retrieval_stops_before_report(client):
    path, auth = start(client)
    wait(client, path, auth)
    answer(client, path, auth)
    wait(client, path, auth)
    pause = client.get(path+"/interrupt", headers=auth).json()
    # The mock insists on six per page, which is outside this edited scope.
    plan = dict(pause["payload"], target_postings=5)
    assert client.post(path+"/resume", headers=auth, json=dict(interrupt_id=pause["interrupt_id"],
        response=dict(approved=True, edited_plan=plan))).status_code == 202
    assert wait(client, path, auth)["status"] == "failed"
    assert "report_generation_started" not in client.get(path+"/events", headers=auth).text
    assert client.get(path+"/report", headers=auth).status_code == 409


def test_explicit_fields_and_rejection(client):
    response = client.post(BASE, json=dict(BODY, role="Python Developer", location="Bangalore",
                                           currency="inr", work_mode="remote")).json()
    path = response["url"]
    auth = {"Authorization": "Bearer "+response["capability"]}
    assert wait(client, path, auth)["status"] == "awaiting_plan_approval"
    pause = client.get(path+"/interrupt", headers=auth).json()
    assert pause["payload"]["preferred_currency"] == "INR" and pause["payload"]["work_mode"] == "remote"
    assert client.post(path+"/resume", headers=auth, json=dict(interrupt_id=pause["interrupt_id"],
        response=dict(approved=False))).status_code == 202
    assert wait(client, path, auth)["status"] == "cancelled"


def test_blocked_publication(client):
    with patch("app.services.report_generation.assemble", side_effect=ValueError("secret")):
        path, auth = start(client)
        for _ in range(2):
            wait(client, path, auth)
            answer(client, path, auth)
        result = wait(client, path, auth)
        assert result["status"] == "failed" and result["reason"]["code"] == "verification_blocked"
        assert not client.get(path+"/verification", headers=auth).json()["publication_eligible"]
        for suffix in ("/report", "/export/json", "/export/markdown"):
            assert client.get(path+suffix, headers=auth).status_code == 409


@pytest.mark.parametrize("failure", [ProviderAuthenticationError, ProviderTimeoutError, ProviderRateLimitError])
def test_safe_failure(client, failure):
    with patch("app.providers.gemini.invoke", side_effect=failure("private-secret")):
        path, auth = start(client)
        result = wait(client, path, auth)
        assert result["status"] == "failed" and result["reason"]["code"] == failure.category
        assert "private-secret" not in str(result) + client.get(path+"/events", headers=auth).text


def test_cancel_and_cleanup():
    with synthetic(max_run_events=3) as app, TestClient(app) as client:
        path, auth = start(client)
        wait(client, path, auth)
        manager = app.state.manager
        run = manager.runs[path.split("/")[-1]]
        assert client.post(path+"/cancel", headers=auth).json()["status"] == "cancelled"
        assert client.post(path+"/cancel", headers=auth).status_code == 409
        assert client.post(path+"/resume", headers=auth, json=dict(interrupt_id="old", response=[])).status_code == 409
        assert client.get(path+"/export/json", headers=auth).status_code == 409
        assert len(run.events) == 3 and "event: reset" in client.get(path+"/events", headers=auth).text
        assert manager.agent.saver.get(config(run.thread))
        run.updated -= timedelta(hours=2)
        client.portal.call(manager.cleanup)
        assert not manager.agent.saver.get(config(run.thread))
        assert client.get(path, headers=auth).status_code == 410
        path, auth = start(client)
        wait(client, path, auth)
        paused = next(iter(manager.runs.values()))
    assert paused.closed and not paused.task and manager.sweeper.done()


def test_inflight_and_capacity():
    entered, release = Event(), Event()

    def blocked(*args):
        entered.set()
        release.wait(10)
        raise ProviderTimeoutError()

    with synthetic(max_active_runs=1) as app, TestClient(app) as client, patch(
            "app.providers.gemini.invoke", side_effect=blocked) as invoke:
        path, auth = start(client)
        try:
            assert entered.wait(3)
            assert client.post(BASE, json=BODY).status_code == 429
            assert client.post(path+"/cancel", headers=auth).json()["status"] == "cancelling"
            assert client.get(path, headers=auth).json()["status"] == "cancelling"
        finally:
            release.set()
        assert wait(client, path, auth)["status"] == "cancelled"
        assert invoke.call_count == 1


def test_retention_and_abandoned_pause():
    with synthetic(max_retained_runs=2) as app, TestClient(app) as client:
        manager = app.state.manager
        path, auth = start(client)
        wait(client, path, auth)
        second, other = start(client)
        wait(client, second, other)
        assert client.post(BASE, json=BODY).status_code == 429
        old, recent = manager.runs.values()
        old.updated -= timedelta(hours=2)
        client.portal.call(manager.cleanup)
        assert old.closed and not manager.agent.saver.get(config(old.thread))
        assert manager.agent.saver.get(config(recent.thread))
        assert client.get(second+"/interrupt", headers=other).status_code == 200


def test_live_stream():
    # urllib bypasses the synthetic HTTPX provider transport.
    with synthetic(heartbeat_seconds=.1) as app, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        base = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", ws="none"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic()+10
            while not server.started and monotonic() < deadline:
                sleep(.02)
            assert server.started

            def fetch(path, headers=None, body=None):
                return urlopen(Request(base+path, headers={"Content-Type": "application/json", **(headers or {})},
                    data=json.dumps(body).encode() if body is not None else None), timeout=5)

            from app.providers import gemini
            invoke = gemini.invoke
            entered, release = Event(), Event()

            def blocked(*args):
                entered.set()
                release.wait(10)
                return invoke(*args)

            with patch.object(gemini, "invoke", side_effect=blocked):
                try:
                    with fetch(BASE, body=BODY) as response:
                        info = json.load(response)
                    path = info["url"]
                    auth = {"Authorization": "Bearer "+info["capability"]}
                    assert entered.wait(3)
                    with fetch(path+"/events", auth) as running:
                        assert running.readline() == b"id: 1\n"
                        assert running.readline() == b"event: run_started\n"
                    with fetch(path, auth) as response:
                        assert json.load(response)["status"] == "running"
                finally:
                    release.set()
            while monotonic() < deadline:
                with fetch(path, auth) as response:
                    if json.load(response)["pending_interrupt"]:
                        break
                sleep(.02)
            with fetch(path+"/events", auth) as first, fetch(path+"/events", auth) as second:
                assert first.readline() == second.readline() == b"id: 1\n"
                while first.readline() != b": heartbeat\n":
                    assert monotonic() < deadline
                with fetch(path, auth) as response:
                    snapshot = json.load(response)
                assert snapshot["status"] == "awaiting_clarification"
            cursor = snapshot["latest_sequence"] - 1
            with fetch(path+"/events", {**auth, "Last-Event-ID": str(cursor)}) as live:
                assert live.readline() == f"id: {cursor+1}\n".encode()
                with fetch(path+"/cancel", auth, {}) as response:
                    assert response.status == 202
                tail = live.read().decode()
                assert f"id: {cursor+2}\n" in tail and "event: run_cancelled" in tail
            assert len(app.state.manager.runs) == 1
        finally:
            server.should_exit = True
            thread.join(10)
            assert not thread.is_alive()
