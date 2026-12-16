import json
from collections import Counter
from datetime import timedelta
from io import BytesIO
from typing import Any
from xml.etree.ElementTree import Element, ParseError

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from sqlalchemy import Connection, bindparam, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.db import categories, results, runs
from app.rules import Rule, classify
from app.schemas import FAILURES, MAX_TESTS, Run


class Problem(Exception):
    def __init__(self, status: int, code: str, message: str, field: str | None = None):
        self.status = status
        self.code = code
        self.message = message
        self.details = [{"field": field, "message": message}] if field else []


def decode_json(data: bytes | str) -> Any:
    try:
        return json.loads(data)
    except (ValueError, RecursionError) as exc:
        raise Problem(400, "invalid_json", "Malformed JSON") from exc


def tag(element: Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def junit_case(element: Element, suite: str) -> dict[str, Any]:
    try:
        duration = float(element.get("time", "0"))
    except ValueError as exc:
        raise Problem(422, "validation_error", "Invalid JUnit time", "tests.duration") from exc
    case = dict(
        name=element.get("name"),
        classname=element.get("classname", ""),
        suite=suite,
        duration=duration,
        status="passed",
    )
    statuses = {"skipped": "skipped", "error": "error", "failure": "failed"}
    for node in element:
        if tag(node) in statuses:
            if case["status"] != "passed":
                raise Problem(
                    422, "validation_error", "Multiple outcomes for one test", "tests.status"
                )
            trace = "".join(node.itertext())
            case.update(
                status=statuses[tag(node)],
                exception_type=node.get("type", ""),
                message=node.get("message", trace[:8192]),
                stack_trace=trace,
            )
    return case


def junit(data: bytes, metadata: dict[str, Any]) -> Run:
    """Project JUnit into the same strict input model as JSON."""
    cases = []
    suites = []
    depth = 0
    try:
        events = ElementTree.iterparse(BytesIO(data), events=("start", "end"), forbid_dtd=True)
        for index, (event, node) in enumerate(events):
            kind = tag(node)
            if event == "start":
                if depth == 0 and kind not in ("testsuite", "testsuites"):
                    raise Problem(400, "invalid_xml", "Expected testsuite or testsuites")
                depth += 1
                if depth > 64 or index > 200000:
                    raise Problem(413, "xml_limit", "XML structure exceeds limits")
                if kind == "testsuite":
                    suites.append(node.get("name", ""))
            else:
                depth -= 1
                if kind == "testcase":
                    if len(cases) >= MAX_TESTS:
                        raise Problem(422, "validation_error", "Too many tests", "tests")
                    cases.append(junit_case(node, suites[-1] if suites else ""))
                    node.clear()
                elif kind == "testsuite":
                    suites.pop()
                    node.clear()
    except (ParseError, DefusedXmlException, LookupError, ValueError) as exc:
        raise Problem(400, "invalid_xml", "Malformed or unsafe JUnit XML") from exc
    if "labels" in metadata:
        metadata["labels"] = decode_json(metadata["labels"])
    return Run.model_validate({**metadata, "tests": cases})


def save_run(conn: Connection, run: Run, rules: list[Rule]) -> tuple[int, bool]:
    start = run.started_at.replace(tzinfo=None)
    end = run.ended_at.replace(tzinfo=None)
    counts = Counter(t.status for t in run.tests)
    row = run.model_dump(exclude={"tests"})
    row.update(
        started_at=start,
        ended_at=end,
        day=start.date(),
        week=start.date() - timedelta(days=start.weekday()),
        duration=(end - start).total_seconds(),
        total=len(run.tests),
        passed=counts["passed"],
        failed=counts["failed"],
        errors=counts["error"],
        skipped=counts["skipped"],
    )
    insert = sqlite_insert if conn.dialect.name == "sqlite" else pg_insert
    stmt = (
        insert(runs)
        .values(**row)
        .on_conflict_do_nothing(index_elements=["project", "build_id"])
        .returning(runs.c.id)
    )
    run_id = conn.scalar(stmt)
    if run_id is None:
        existing = conn.execute(
            select(runs.c.id).where(runs.c.project == run.project, runs.c.build_id == run.build_id)
        ).scalar_one()
        return existing, False

    breakdown: Counter[str] = Counter()
    batch = []
    for pos, test in enumerate(run.tests):
        category = None
        if test.status in FAILURES:
            category = classify(rules, test.message, test.exception_type)
            breakdown[category] += 1
        batch.append(dict(run_id=run_id, position=pos, category=category, **test.model_dump()))
    if batch:
        conn.execute(results.insert(), batch)
    if breakdown:
        conn.execute(
            categories.insert(),
            [dict(run_id=run_id, category=k, count=v) for k, v in breakdown.items()],
        )
    return run_id, True


def reclassify(conn: Connection, rules: list[Rule]) -> int:
    """Keyset batches keep memory bounded. Run offline with writers paused."""
    c = results.c
    updated = 0
    last = (0, -1)
    while True:
        rows = conn.execute(
            select(c.run_id, c.position, c.message, c.exception_type)
            .where(
                c.status.in_(FAILURES),
                (c.run_id > last[0]) | ((c.run_id == last[0]) & (c.position > last[1])),
            )
            .order_by(c.run_id, c.position)
            .limit(1000)
        ).all()
        if not rows:
            break
        conn.execute(
            results.update()
            .where(c.run_id == bindparam("rid"), c.position == bindparam("pos"))
            .values(category=bindparam("value")),
            [
                dict(
                    rid=r.run_id, pos=r.position, value=classify(rules, r.message, r.exception_type)
                )
                for r in rows
            ],
        )
        last = rows[-1].run_id, rows[-1].position
        updated += len(rows)
    conn.execute(categories.delete())
    conn.execute(
        categories.insert().from_select(
            ["run_id", "category", "count"],
            select(c.run_id, c.category, func.count())
            .where(c.category.is_not(None))
            .group_by(c.run_id, c.category),
        )
    )
    return updated
