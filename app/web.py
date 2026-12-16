import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import parse_qs, urlencode

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import Engine, select
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.config import ROOT
from app.db import runs
from app.ingest import Problem, decode_json, junit, save_run
from app.queries import Filters, choices, overview, run_detail, run_list, signals
from app.rules import load_rules
from app.schemas import MAX_BODY, MAX_XML, Run
from app.security import SESSION_SECONDS, Access, Limiter, key_project, source

templates = Jinja2Templates(directory=ROOT / "app/templates")
logger = logging.getLogger("pulse")
logger.setLevel(logging.INFO)
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())


def duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    mins, secs = divmod(round(seconds), 60)
    return f"{mins}m {secs:02}s" if mins else f"{secs}s"


templates.env.filters.update(
    duration=duration,
    number=lambda n: f"{n:,}",
    percent=lambda n: "—" if n is None else f"{n:.1f}%",
)


async def body(request: Request, limit: int) -> bytes:
    length = request.headers.get("content-length")
    too_large = Problem(413, "payload_too_large", f"Payload exceeds {limit} bytes")
    if length:
        if not length.isdecimal() or len(length) > 20:
            raise Problem(400, "invalid_length", "Invalid Content-Length")
        if int(length) > limit:
            raise too_large
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > limit:
            raise too_large
        data.extend(chunk)
    return bytes(data)


def error(
    request: Request, status: int, code: str, message: str, details: list | None = None
) -> JSONResponse:
    return JSONResponse(
        dict(
            status_code=status,
            code=code,
            message=message,
            details=details or [],
            request_id=request.state.request_id,
        ),
        status_code=status,
        headers={"Retry-After": "60"} if status == 429 else None,
    )


def validation(request: Request, exc: ValidationError | RequestValidationError) -> JSONResponse:
    details = [
        dict(field=".".join(map(str, e["loc"])) or "body", message=e["msg"])
        for e in exc.errors()[:25]
    ]
    return error(request, 422, "validation_error", "Check the submitted fields", details)


def create_app(engine: Engine, password: str, secure: bool = True) -> FastAPI:
    access = Access(password)
    limiter = Limiter()
    rules = load_rules()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(openapi_url=None, lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")
    app.add_exception_handler(RequestValidationError, validation)
    app.add_exception_handler(ValidationError, validation)

    @app.exception_handler(Problem)
    async def problem(request: Request, exc: Problem) -> JSONResponse:
        return error(request, exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return error(request, exc.status_code, "http_error", str(exc.detail))

    @app.middleware("http")
    async def audit(request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.request_id = uuid.uuid4().hex
        start = time.perf_counter()
        log = dict(request_id=request.state.request_id, method=request.method)
        try:
            response = await call_next(request)
        except Exception as exc:
            log["exception"] = type(exc).__name__
            response = error(request, 500, "internal_error", "Unexpected server error")
        response.headers.update(
            {
                "X-Request-ID": request.state.request_id,
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; style-src 'self' 'unsafe-inline'",
                "Cache-Control": "no-store"
                if not request.url.path.startswith("/static/")
                else "public, max-age=3600",
            }
        )
        log.update(
            route=getattr(request.scope.get("route"), "path", "other"),
            status=response.status_code,
            ms=round((time.perf_counter() - start) * 1000, 2),
        )
        logger.info(json.dumps(log))
        return response

    @app.get("/health")
    def health() -> dict[str, str]:
        with engine.connect() as conn:
            conn.execute(select(runs.c.id).limit(1))
        return {"status": "ok"}

    @app.get("/login")
    def login(request: Request) -> Response:
        return templates.TemplateResponse(request, "login.html", {})

    @app.post("/login")
    async def signin(request: Request) -> Response:
        limiter.check("login:" + source(request), 10)
        raw = await body(request, 1024)
        value = parse_qs(raw.decode("utf8", "replace")).get("password", [""])[0]
        if not access.valid(value):
            return templates.TemplateResponse(
                request, "login.html", {"invalid": True}, status_code=401
            )
        response = RedirectResponse("/", 303)
        response.set_cookie(
            "session",
            access.signer.dumps("viewer"),
            max_age=SESSION_SECONDS,
            secure=secure,
            httponly=True,
            samesite="strict",
        )
        return response

    @app.post("/logout")
    def logout() -> Response:
        response = RedirectResponse("/login", 303)
        response.delete_cookie("session")
        return response

    def ingest(data: bytes, xml: bool, params: dict[str, str], project: str) -> JSONResponse:
        run = junit(data, params) if xml else Run.model_validate(decode_json(data))
        if project != run.project:
            raise Problem(403, "wrong_project", "API key does not match this project")
        with engine.begin() as conn:
            run_id, created = save_run(conn, run, rules)
        return JSONResponse({"id": run_id, "created": created}, status_code=201 if created else 200)

    @app.post("/api/runs")
    async def submit(request: Request) -> Response:
        limiter.check("ip:" + source(request), 120)
        project = await run_in_threadpool(key_project, engine, request.headers.get("x-api-key", ""))
        limiter.check("project:" + project, 60)
        content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if content_type not in ("application/json", "application/xml", "text/xml"):
            raise Problem(
                415, "unsupported_media_type", "Send raw application/json or application/xml"
            )
        xml = content_type != "application/json"
        data = await body(request, MAX_XML if xml else MAX_BODY)
        if len(request.scope["query_string"]) > 16384:
            raise Problem(413, "metadata_too_large", "Query string exceeds 16 KiB")
        return await run_in_threadpool(ingest, data, xml, dict(request.query_params), project)

    def dashboard(request: Request, view: str, run_id: int | None = None) -> Response:
        api = request.url.path.startswith("/api/")
        if not access.authenticated(request):
            if not api:
                return RedirectResponse("/login", 303)
            raise Problem(401, "unauthorized", "Dashboard authentication required")
        filters = Filters.model_validate({k: v for k, v in request.query_params.items() if v != ""})
        data: dict[str, Any] = {}
        with engine.connect() as conn:
            # Keep all of a page's totals and rows on one committed snapshot.
            if conn.dialect.name == "postgresql":
                conn.execution_options(isolation_level="REPEATABLE READ")
            else:
                conn.exec_driver_sql("BEGIN")
            if view == "overview":
                data = overview(conn, filters)
                if not api:
                    data.update(run_list(conn, filters, 5))
            elif view == "runs":
                data = run_list(conn, filters)
            elif view == "signals":
                data = signals(conn, filters)
            elif run_id is not None:
                detail = run_detail(conn, run_id, filters.page)
                if detail is None:
                    raise Problem(404, "not_found", "Run not found")
                data = detail
            if api:
                return JSONResponse(jsonable_encoder(data))
            if view != "detail":
                data["options"] = choices(conn)

        def link(path: str = "", **changes: Any) -> str:
            params = filters.model_dump(exclude_defaults=True)
            params.pop("page", None)
            params.update(changes)
            query = urlencode({k: v for k, v in params.items() if v is not None})
            return (path or request.url.path) + ("?" + query if query else "")

        return templates.TemplateResponse(
            request,
            view + ".html",
            dict(view=view, filters=filters, link=link, **data),
        )

    @app.get("/")
    @app.get("/api/overview")
    def home(request: Request) -> Response:
        return dashboard(request, "overview")

    @app.get("/runs")
    @app.get("/api/runs")
    def listing(request: Request) -> Response:
        return dashboard(request, "runs")

    @app.get("/runs/{run_id}")
    @app.get("/api/runs/{run_id}")
    def detail(request: Request, run_id: int) -> Response:
        if not 0 < run_id <= 2147483647:
            raise Problem(404, "not_found", "Run not found")
        return dashboard(request, "detail", run_id)

    @app.get("/signals")
    @app.get("/api/signals")
    def changes(request: Request) -> Response:
        return dashboard(request, "signals")

    return app
