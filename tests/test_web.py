import json
import logging

import pytest

from app.security import Access, Limiter


def test_pages(client, run, headers, password) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").url.path == "/login"
    assert client.post("/login", data={"password": "wrong"}).status_code == 401
    assert client.post("/login", data={"password": password}).status_code == 200
    run["tests"][1].update(
        message="<script>bad()</script>", stack_trace="<img src=x onerror=bad()>"
    )
    result = client.post("/api/runs", headers=headers, json=run).json()
    for path in ("/", "/runs", "/signals", "/signals?kind=flaky", "/?bucket=week&project=store"):
        page = client.get(path)
        assert page.status_code == 200 and "TestPulse" in page.text
    detail = client.get(f"/runs/{result['id']}")
    assert "&lt;script&gt;" in detail.text and "&lt;img" in detail.text
    assert "<script>bad" not in detail.text
    assert client.get("/api/runs/999").status_code == 404
    assert client.get("/api/runs/0").status_code == 404
    assert client.get("/api/runs/bad").status_code == 422
    assert client.get("/api/overview?start=2026-03-01&end=2026-02-01").status_code == 422
    client.post("/logout")
    assert client.get("/api/signals").status_code == 401


def test_limits(client, headers, monkeypatch) -> None:
    monkeypatch.setattr("app.security.monotonic", lambda: 600)
    for _ in range(60):
        assert client.post("/api/runs", headers=headers).status_code == 415
    response = client.post("/api/runs", headers=headers)
    assert response.status_code == 429 and response.headers["retry-after"] == "60"
    monkeypatch.setattr("app.security.monotonic", lambda: 660)
    assert client.post("/api/runs", headers=headers).status_code == 415


def test_errors(client, caplog, monkeypatch) -> None:
    with pytest.raises(ValueError):
        Access("")

    def broken(*args) -> None:
        raise RuntimeError("sensitive data")

    monkeypatch.setattr(Limiter, "check", broken)
    with caplog.at_level(logging.INFO, logger="pulse"):
        res = client.post("/api/runs")
    assert res.status_code == 500 and res.json()["code"] == "internal_error"
    assert "sensitive data" not in res.text and "Traceback" not in res.text
    record = next(json.loads(r.message) for r in caplog.records if r.name == "pulse")
    assert record["request_id"] == res.headers["x-request-id"]
    assert client.get("/missing").json()["status_code"] == 404


def test_empty_and_skipped(client, run, headers, auth) -> None:
    assert "No runs found" in client.get("/", headers=auth).text
    for i, tests in enumerate([[], [dict(name="flights", status="skipped")]]):
        saved = client.post(
            "/api/runs", json=dict(run, build_id=str(i), tests=tests), headers=headers
        )
        data = client.get(f"/api/runs/{saved.json()['id']}", headers=auth).json()
        assert data["run"]["pass_rate"] is None
        assert data["run"]["skipped"] == i
    assert "No failures" in client.get("/", headers=auth).text
    assert client.get("/api/overview", headers=auth).json()["summary"]["pass_rate"] is None


def test_untrusted_filters(client, headers, run, auth) -> None:
    client.post("/api/runs", json=run, headers=headers)
    res = client.get("/api/overview", params={"branch": "' OR 1=1 --"}, headers=auth)
    assert res.json()["summary"]["runs"] == 0
    for query in ("bucket=month", "page=0", "window=200", "kind=unexpected"):
        assert client.get("/api/signals?" + query, headers=auth).status_code == 422
    page = client.get(
        "/api/signals?project=store&branch=main&environment=qa&start=2026-03-02&kind=new",
        headers=auth,
    )
    assert {row["name"] for row in page.json()["rows"]} == {"refund", "search"}
