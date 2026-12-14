from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from scripts.demo_api import BASE, answer, wait


def test_public_demo():
    origin = "https://example.vercel.app"
    cfg = Settings(_env_file=None, public_demo=True, allowed_origins=[origin],
                   starts_per_hour=1, google_api_key="unused", adzuna_app_key="unused")
    assert not cfg.google_api_key and not cfg.adzuna_app_key
    with TestClient(create_app(cfg), base_url="https://example.onrender.com",
                    headers={"Origin": origin}) as client, patch.object(
            httpx.HTTPTransport, "handle_request", side_effect=AssertionError) as network:
        assert client.get("/api/health").json() == {"status": "ok"}
        headers = {"Access-Control-Request-Method": "GET",
                   "Access-Control-Request-Headers": "authorization,last-event-id"}
        assert client.options(BASE + "/id/events", headers=headers).status_code == 200
        assert client.options(BASE, headers={**headers, "Origin": "https://other.test"}).status_code == 400
        body = {"request": "custom input"}
        accepted = client.post(BASE, json=body).raise_for_status().json()
        path = accepted["url"]
        auth = {"Authorization": "Bearer " + accepted["capability"]}
        assert client.get(path).status_code == 401
        for status in ("awaiting_clarification", "awaiting_plan_approval", "completed"):
            snapshot = wait(client, path, auth)
            assert snapshot["status"] == status, snapshot
            if status != "completed":
                answer(client, path, auth)
        assert client.post(BASE, json=body).status_code == 429
        stream = client.get(path + "/events", headers={**auth, "Last-Event-ID": "1"})
        assert "run_completed" in stream.text
        assert stream.headers["access-control-allow-origin"] == origin
        for kind in ("json", "markdown"):
            result = client.get(path + "/export/" + kind, headers=auth).raise_for_status()
            assert "Content-Disposition" in result.headers["access-control-expose-headers"]
            assert "SYNTHETIC ONLY" in result.text and "custom input" not in result.text
        network.assert_not_called()
