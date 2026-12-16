import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select

from app.db import results, runs
from app.schemas import MAX_BODY, MAX_TESTS, MAX_XML

XML = {"content-type": "application/xml"}


def test_end_to_end(client, headers, auth, run, engine) -> None:
    first = client.post("/api/runs", json=run, headers=headers)
    assert first.status_code == 201
    assert first.json()["created"] is True
    again = client.post("/api/runs", json=dict(run, tests=[]), headers=headers)
    assert again.status_code == 200 and again.json() == dict(id=first.json()["id"], created=False)
    with engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(results)) == 4
    data = client.get("/api/overview", headers=auth).json()
    assert data["summary"] == dict(
        runs=1,
        total=4,
        passed=1,
        failed=1,
        errors=1,
        skipped=1,
        failures=2,
        pass_rate=33.33,
        avg_duration=60,
    )
    assert [v["category"] for v in data["categories"]] == ["Assertion", "Network/Connection"]
    detail = client.get(f"/api/runs/{first.json()['id']}", headers=auth).json()
    assert detail["run"]["labels"] == run["labels"]
    assert detail["rows"][0]["stack_trace"] == "stack"
    assert client.get("/api/runs", headers=auth).json()["rows"][0]["pass_rate"] == 33.33


def test_concurrent_retry(client, run, headers) -> None:
    with ThreadPoolExecutor(max_workers=4) as workers:
        responses = list(
            workers.map(lambda _: client.post("/api/runs", json=run, headers=headers), range(4))
        )
    assert sorted(r.status_code for r in responses) == [200, 200, 200, 201]
    assert len({r.json()["id"] for r in responses}) == 1


def test_junit(client, headers, run, auth) -> None:
    run.pop("tests")
    run["labels"] = json.dumps(run["labels"])
    xml = b"""<testsuites xmlns="urn:ci"><testsuite name="web"><testcase name="happy"/>
    <testcase name="slow" classname="Browser" time="2.3">
    <failure type="TimeoutException" message="waited">line 9</failure></testcase>
    <testcase name="broken"><error>setup failed</error></testcase>
    <testcase name="todo"><skipped/></testcase></testsuite></testsuites>"""
    res = client.post("/api/runs", params=run, headers=XML | headers, content=xml)
    assert res.status_code == 201
    data = client.get(f"/api/runs/{res.json()['id']}", headers=auth).json()
    assert data["run"]["pass_rate"] == 33.33 and data["run"]["labels"]["team"] == "payments"
    test = data["rows"][0]
    assert (
        test["suite"],
        test["classname"],
        test["duration"],
        test["category"],
        test["stack_trace"],
    ) == ("web", "Browser", 2.3, "Timeout", "line 9")
    assert data["rows"][1]["category"] == "Environment/Setup"


@pytest.mark.parametrize(
    ("xml", "status"),
    [
        ("<testsuites>", 400),
        ("<bogus/>", 400),
        (
            '<!DOCTYPE testsuite [<!ENTITY xxe SYSTEM "file:///etc/hostname">]><testsuite><testcase name="&xxe;"/></testsuite>',
            400,
        ),
        ('<!DOCTYPE testsuite [<!ENTITY expand "x">]><testsuite>&expand;</testsuite>', 400),
        ('<testsuite><testcase time="bad"/></testsuite>', 422),
        ("<testsuite><testcase><failure/><skipped/></testcase></testsuite>", 422),
        ("<testsuite>" * 65, 413),
        ("<testsuite><testcase /></testsuite>", 422),
    ],
)
def test_invalid_junit(client, headers, xml, status) -> None:
    res = client.post("/api/runs", content=xml, headers=XML | headers)
    assert res.status_code == status
    assert res.json()["code"] in {"invalid_xml", "validation_error", "xml_limit"}


@pytest.mark.parametrize(
    ("patch", "field"),
    [
        ({"project": 34}, "project"),
        ({"branch": " "}, "branch"),
        ({"commit_sha": "bad"}, "commit_sha"),
        ({"started_at": 123}, "started_at"),
        ({"ended_at": "no-date"}, "ended_at"),
        ({"started_at": "2026-04-05T00:00:00Z"}, "body"),
        ({"build_url": "javascript:alert(1)"}, "build_url"),
        ({"build_url": "https://user@ci.test"}, "build_url"),
        ({"tests": [dict(name="ok", status="passed", duration="2.2")]}, "tests.0.duration"),
        ({"tests": [dict(name="ok", status="whatever")]}, "tests.0.status"),
        ({"labels": {"a": "a" * 251}}, "labels.a"),
        ({"labels": {"a": "x\x00"}}, "labels.a"),
        ({"tests": [dict(name="ok", status="passed")] * 2}, "body"),
        ({"unexpected": "abc"}, "unexpected"),
    ],
)
def test_validation(client, run, headers, patch, field) -> None:
    res = client.post("/api/runs", headers=headers, json=run | patch)
    assert res.status_code == 422 and res.json()["details"][0]["field"] == field
    assert res.json()["request_id"] == res.headers["x-request-id"]


def test_limits_and_missing(client, run, headers, engine) -> None:
    res = client.post("/api/runs", headers=headers, json={})
    assert "project" in [d["field"] for d in res.json()["details"]]
    assert client.post("/api/runs", headers=headers, content="invalid").status_code == 415
    assert (
        client.post(
            "/api/runs", headers=headers | {"Content-Type": "application/json"}, content="{"
        ).status_code
        == 400
    )
    assert (
        client.post("/api/runs", headers=headers | XML, content=b"x" * (MAX_XML + 1)).status_code
        == 413
    )
    assert (
        client.post(
            "/api/runs",
            headers=headers | {"content-type": "application/json"},
            content=iter([b"x" * MAX_BODY, b"!"]),
        ).status_code
        == 413
    )
    tests = [dict(name=str(i), status="passed") for i in range(MAX_TESTS + 1)]
    assert client.post("/api/runs", headers=headers, json=run | {"tests": tests}).status_code == 422
    assert (
        client.post(
            "/api/runs",
            headers=headers | XML,
            content="<testsuite>" + "<testcase/>" * len(tests) + "</testsuite>",
        ).status_code
        == 422
    )
    with engine.connect() as conn:
        assert not conn.scalar(select(func.count()).select_from(runs))


def test_scope(client, run, headers) -> None:
    for h in ({}, {"X-API-Key": "wrong"}):
        assert client.post("/api/runs", headers=h, json=run).status_code == 401
    assert (
        client.post("/api/runs", headers=headers, json=dict(run, project="other")).status_code
        == 403
    )
    assert client.get("/api/overview", headers=headers).status_code == 401
