import hashlib
import secrets
from threading import Lock
from time import monotonic

from fastapi import Request
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import Engine, select

from app.db import keys
from app.ingest import Problem


class Limiter:
    """Per-worker fixed minutes, bounded memory, guarded across threads."""

    def __init__(self) -> None:
        self.lock = Lock()
        self.minute = -1
        self.counts: dict[str, int] = {}

    def check(self, key: str, limit: int) -> None:
        with self.lock:
            now = int(monotonic() // 60)
            if self.minute != now:
                self.minute = now
                self.counts.clear()
            if (len(self.counts) >= 10000 and key not in self.counts) or self.counts.get(
                key, 0
            ) >= limit:
                raise Problem(429, "rate_limited", "Too many requests. Retry in one minute.")
            self.counts[key] = self.counts.get(key, 0) + 1


def source(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def key_project(engine: Engine, token: str) -> str:
    if not 1 <= len(token) <= 128:
        raise Problem(401, "invalid_key", "A valid X-API-Key is required")
    digest = hashlib.sha256(token.encode()).hexdigest()
    with engine.connect() as conn:
        project = conn.scalar(select(keys.c.project).where(keys.c.digest == digest))
    if project is None:
        raise Problem(401, "invalid_key", "A valid X-API-Key is required")
    return project


SESSION_SECONDS = 8 * 3600


class Access:
    def __init__(self, password: str) -> None:
        if len(password) < 24:
            raise ValueError("Set DASHBOARD_PASSWORD to a random value of at least 24 characters")
        self.password = password.encode()
        self.signer = URLSafeTimedSerializer(password, salt="dashboard-read")

    def valid(self, password: str) -> bool:
        return secrets.compare_digest(self.password, password.encode())

    def authenticated(self, request: Request) -> bool:
        header = request.headers.get("authorization", "")
        if header.startswith("Bearer "):
            return self.valid(header[7:])
        try:
            return (
                self.signer.loads(request.cookies.get("session", ""), max_age=SESSION_SECONDS)
                == "viewer"
            )
        except BadSignature:
            return False
