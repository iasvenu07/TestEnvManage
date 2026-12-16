"""Read paths. Overview touches only runs and the category rollup."""

from datetime import date
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import Connection, Select, case, func, select, true
from sqlalchemy.sql.elements import ColumnElement

from app.db import categories, results, runs
from app.schemas import FAILURES, Branch, Environment, Project

PAGE_SIZE = 20
r = runs.c
t = results.c
c = categories.c


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: Project | None = None
    branch: Branch | None = None
    environment: Environment | None = None
    start: date | None = None
    end: date | None = None
    bucket: Literal["day", "week"] = "day"
    page: int = Field(default=1, ge=1, le=1000000)
    kind: Literal["regression", "new", "fixed", "flaky"] = "regression"
    window: int = Field(default=10, ge=2, le=50)

    @model_validator(mode="after")
    def dates(self) -> Self:
        if self.start and self.end and self.end < self.start:
            raise ValueError("end must be on or after start")
        return self

    def conditions(self) -> list[ColumnElement[bool]]:
        where = []
        for col, value in [
            (r.project, self.project),
            (r.branch, self.branch),
            (r.environment, self.environment),
        ]:
            if value is not None:
                where.append(col == value)
        if self.start:
            where.append(r.day >= self.start)
        if self.end:
            where.append(r.day <= self.end)
        return where


def pass_rate(passed: int, total: int, skipped: int) -> float | None:
    executed = total - skipped
    return round(100 * passed / executed, 2) if executed else None


def summary(row: Any) -> dict[str, Any]:
    data = dict(row)
    data["failures"] = data["failed"] + data["errors"]
    data["pass_rate"] = pass_rate(data["passed"], data["total"], data["skipped"])
    return data


def overview(conn: Connection, filters: Filters) -> dict[str, Any]:
    where = filters.conditions()
    bucket = r[filters.bucket]
    aggregates = [
        func.count().label("runs"),
        func.avg(r.duration).label("avg_duration"),
        *(
            func.coalesce(func.sum(r[field]), 0).label(field)
            for field in ("total", "passed", "failed", "errors", "skipped")
        ),
    ]
    totals = conn.execute(select(*aggregates).where(*where)).mappings().one()
    projects = select(r.project, *aggregates).where(*where).group_by(r.project).order_by(r.project)
    trend = (
        select(bucket.label("date"), *aggregates).where(*where).group_by(bucket).order_by(bucket)
    )
    count = func.sum(c.count).label("count")
    breakdown = (
        select(c.category, count)
        .join(runs)
        .where(*where)
        .group_by(c.category)
        .order_by(count.desc(), c.category)
    )
    return dict(
        summary=summary(totals),
        projects=[summary(row) for row in conn.execute(projects).mappings()],
        trend=[
            dict(summary(row), date=row.date.isoformat()) for row in conn.execute(trend).mappings()
        ],
        categories=[dict(row) for row in conn.execute(breakdown).mappings()],
    )


def choices(conn: Connection) -> dict[str, list[str]]:
    return {
        col.name: list(conn.scalars(select(col).distinct().order_by(col)))
        for col in (r.project, r.branch, r.environment)
    }


def paginate(conn: Connection, query: Select, page: int, size: int = PAGE_SIZE) -> dict[str, Any]:
    rows = conn.execute(query.limit(size + 1).offset((page - 1) * size)).mappings().all()
    return dict(rows=[dict(row) for row in rows[:size]], page=page, has_next=len(rows) > size)


def run_list(conn: Connection, filters: Filters, size: int = PAGE_SIZE) -> dict[str, Any]:
    query = select(runs).where(*filters.conditions()).order_by(r.started_at.desc(), r.id.desc())
    data = paginate(conn, query, filters.page, size)
    data["rows"] = [summary(row) for row in data["rows"]]
    return data


def run_detail(conn: Connection, run_id: int, page: int) -> dict[str, Any] | None:
    row = conn.execute(select(runs).where(r.id == run_id)).mappings().first()
    if row is None:
        return None
    failures = (
        select(results).where(t.run_id == run_id, t.status.in_(FAILURES)).order_by(t.position)
    )
    return dict(run=summary(row), **paginate(conn, failures, page))


def signals(conn: Connection, filters: Filters) -> dict[str, Any]:
    """Rank runs before joining their results. Never compare unrelated streams."""
    stream = [r.project, r.branch, r.environment]
    limit = filters.window if filters.kind == "flaky" else 2
    order = (r.started_at.desc(), r.id.desc())
    if conn.dialect.name == "postgresql":
        # Transaction-local headroom for hashing across the recent test identities.
        conn.execute(select(func.set_config("work_mem", "16MB", True)))
        # Give Postgres an accurate cardinality bound before joining the large table.
        # Each stream can read its top N directly from ix_runs_stream in reverse.
        streams = select(*stream).where(*filters.conditions()).distinct().subquery()
        rank = func.row_number().over(order_by=order)
        recent = (
            select(r.id, rank.label("rank"))
            .where(*(col == streams.c[col.name] for col in stream), *filters.conditions())
            .order_by(*order)
            .limit(limit)
            .lateral()
        )
        ranked = (
            select(*streams.c, recent.c.id, recent.c.rank)
            .select_from(streams.join(recent, true()))
            .cte("ranked")
        )
    else:
        rank = func.row_number().over(partition_by=stream, order_by=order)
        ranked = (
            select(r.id, *stream, rank.label("rank")).where(*filters.conditions()).cte("ranked")
        )
    k = ranked.c
    identity = [k.project, k.branch, k.environment, t.suite, t.classname, t.name]
    passed = t.status == "passed"
    failed = t.status.in_(FAILURES)
    had_pass = func.max(case((passed, 1), else_=0))
    had_failure = func.max(case((failed, 1), else_=0))
    latest = func.max(case((k.rank == 1, t.status)))
    previous = func.max(case((k.rank == 2, t.status)))
    conditions = {
        "regression": (latest.in_(FAILURES)) & (previous == "passed"),
        "fixed": (latest == "passed") & previous.in_(FAILURES),
        "new": latest.in_(FAILURES) & (previous.is_(None) | (previous == "skipped")),
        "flaky": (had_pass == 1) & (had_failure == 1),
    }
    query = (
        select(
            *identity,
            latest.label("latest"),
            previous.label("previous"),
            func.sum(case((failed, 1), else_=0)).label("failures"),
            func.sum(case((passed, 1), else_=0)).label("passes"),
            func.max(case((k.rank == 1, t.run_id))).label("latest_id"),
        )
        .select_from(ranked.join(results, t.run_id == k.id))
        .where(k.rank <= limit)
        .group_by(*identity)
        .having(conditions[filters.kind])
        .order_by(func.sum(case((failed, 1), else_=0)).desc(), *identity)
    )
    return paginate(conn, query, filters.page)
