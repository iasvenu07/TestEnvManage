import hashlib
import os
import secrets
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from app.db import database, keys
from app.web import create_app


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    url = f"sqlite:///{tmp_path}/case.db"
    admin = None
    if pg := os.getenv("TEST_DATABASE_URL"):
        schema = "test_" + secrets.token_hex(10)
        admin = database(pg)
        with admin.begin() as conn:
            conn.execute(CreateSchema(schema))
        url = (
            make_url(pg)
            .update_query_dict({"options": f"-csearch_path={schema}"})
            .render_as_string(hide_password=False)
        )
    config = Config("alembic.ini")
    config.attributes["url"] = url
    command.upgrade(config, "head")
    db = database(url)
    try:
        yield db
    finally:
        db.dispose()
        if admin:
            with admin.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True))
            admin.dispose()


@pytest.fixture
def password() -> str:
    return secrets.token_urlsafe(32)


@pytest.fixture
def client(engine: Engine, password: str) -> Iterator[TestClient]:
    with TestClient(create_app(engine, password, secure=False)) as client:
        yield client


@pytest.fixture
def headers(engine: Engine) -> dict[str, str]:
    token = secrets.token_urlsafe(32)
    with engine.begin() as conn:
        conn.execute(
            keys.insert().values(project="store", digest=hashlib.sha256(token.encode()).hexdigest())
        )
    return {"X-API-Key": token}


@pytest.fixture
def auth(password: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {password}"}


@pytest.fixture
def run() -> dict:
    return dict(
        project="store",
        branch="main",
        environment="qa",
        build_id="42",
        commit_sha="abcd123",
        build_url="https://ci.example.org/jobs/42",
        started_at="2026-03-02T12:00:00Z",
        ended_at="2026-03-02T12:01:00Z",
        labels={"team": "payments"},
        tests=[
            dict(name="pay", status="passed", duration=2.0),
            dict(
                name="refund",
                status="failed",
                exception_type="AssertionError",
                message="wrong",
                stack_trace="stack",
            ),
            dict(name="delete", status="skipped"),
            dict(name="search", status="error", message="DNS lookup failed"),
        ],
    )
