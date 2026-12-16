"""Relational schema. All database timestamps are naive UTC."""

import sqlite3

from sqlalchemy import (
    JSON,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.engine import Engine
from sqlalchemy.pool import ConnectionPoolEntry

metadata = MetaData()
keys = Table(
    "api_keys",
    metadata,
    Column("digest", String(64), primary_key=True),
    Column("project", String(80), nullable=False),
)
runs = Table(
    "runs",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("project", String(80), nullable=False),
    Column("build_id", String(128), nullable=False),
    Column("branch", String(150), nullable=False),
    Column("commit_sha", String(64), nullable=False),
    Column("environment", String(60), nullable=False),
    Column("build_url", String(2048), nullable=False),
    Column("labels", JSON, nullable=False),
    Column("started_at", DateTime, nullable=False),
    Column("ended_at", DateTime, nullable=False),
    Column("day", Date, nullable=False),
    Column("week", Date, nullable=False),
    Column("duration", Float, nullable=False),
    Column("total", Integer, nullable=False),
    Column("passed", Integer, nullable=False),
    Column("failed", Integer, nullable=False),
    Column("errors", Integer, nullable=False),
    Column("skipped", Integer, nullable=False),
    UniqueConstraint("project", "build_id", name="uq_build"),
    Index("ix_runs_day", "day"),
    Index("ix_runs_project_day", "project", "day"),
    Index("ix_runs_order", "started_at", "id"),
    Index("ix_runs_stream", "project", "branch", "environment", "started_at", "id"),
)
results = Table(
    "results",
    metadata,
    Column("run_id", ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True),
    Column("position", Integer, primary_key=True),
    Column("suite", String(200), nullable=False),
    Column("classname", String(250), nullable=False),
    Column("name", String(400), nullable=False),
    Column("status", String(10), nullable=False),
    Column("duration", Float, nullable=False),
    Column("message", Text, nullable=False),
    Column("exception_type", String(250), nullable=False),
    Column("stack_trace", Text, nullable=False),
    Column("category", String(80)),
    Index("ix_results_status", "run_id", "status", "position"),
)
categories = Table(
    "run_categories",
    metadata,
    Column("run_id", ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True),
    Column("category", String(80), primary_key=True),
    Column("count", Integer, nullable=False),
)


def database(url: str) -> Engine:
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def setup(connection: sqlite3.Connection, _record: ConnectionPoolEntry) -> None:
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA busy_timeout=10000")

    return engine
