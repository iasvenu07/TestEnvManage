"""Deterministic synthetic CI runs. Only seeds an empty, migrated database."""

import argparse
import hashlib
import math
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.config import database_url
from app.db import database, runs
from app.ingest import save_run
from app.rules import load_rules
from app.schemas import MAX_TESTS, Case, Run

PROJECTS = ["checkout-api", "web-storefront", "auth-service", "mobile-app"]
STREAMS = [("main", "production"), ("develop", "staging"), ("main", "staging")]
OUTCOMES = [
    ("AssertionError", "Expected status 200, received 409"),
    ("TimeoutException", "Timed out waiting for response after 30s"),
    ("ConnectionError", "Connection reset by peer"),
    ("NoSuchElementException", "Unable to locate element: [data-qa=continue]"),
    ("SetupError", "Fixture database unavailable"),
    ("RuntimeError", "Process returned code 1"),
]
SUITES = ["checkout", "catalog", "accounts", "orders", "billing", "search", "delivery", "profile"]


def generate(count: int, size: int) -> None:
    engine = database(database_url())
    rng = random.Random(42)
    rules = load_rules()
    now = datetime.now(UTC).replace(microsecond=0) - timedelta(minutes=9)
    samples = [
        Case(
            name=f"test_{SUITES[j % 8]}_{['create', 'update', 'delete', 'list', 'validate'][j % 5]}_{j:03}",
            suite=SUITES[j % 8],
            classname="IntegrationTests",
            status="passed",
            duration=round(rng.random() * 2, 3),
        )
        for j in range(size)
    ]
    with engine.connect() as conn:
        if conn.scalar(select(runs.c.id).limit(1)) is not None:
            raise SystemExit("Seed requires an empty runs table")
    for offset in range(0, count, 100):
        with engine.begin() as conn:
            for i in range(offset, min(offset + 100, count)):
                age = (count - 1 - i) * 29.95 / count
                age += 0.16 * math.sin(age * 2.1)
                start = now - timedelta(days=age)
                project = PROJECTS[i % len(PROJECTS)]
                stream = i // len(PROJECTS)
                branch, env = STREAMS[stream % len(STREAMS)]
                failure_rate = (
                    0.025
                    + age * 0.001
                    + 0.014 * math.sin(age * 1.7)
                    + 0.009 * math.cos(age * 3)
                    + rng.uniform(-0.021, 0.021)
                )
                failed = max(0, round(size * failure_rate))
                if i % 9 == 0 or i in (count - 1, count - 3):
                    failed = 0
                skipped = round(size * rng.uniform(0.005, 0.035))
                tests = samples.copy()
                for n, idx in enumerate(rng.sample(range(size), failed + skipped)):
                    if n >= failed:
                        tests[idx] = samples[idx].model_copy(update={"status": "skipped"})
                        continue
                    kind, msg = rng.choices(OUTCOMES, [40, 24, 15, 10, 7, 4])[0]
                    tests[idx] = samples[idx].model_copy(
                        update=dict(
                            status="error" if n % 8 == 7 else "failed",
                            message=msg,
                            exception_type=kind,
                            stack_trace=f'File "tests/test_{samples[idx].suite}.py", line {idx + 10}, in {samples[idx].name}\n    check_response(response)\n{kind}: {msg}',
                        )
                    )
                build = 8100 + i
                end = start + timedelta(seconds=rng.randint(95, 390))
                run = Run(
                    project=project,
                    build_id=str(build),
                    branch=branch,
                    environment=env,
                    commit_sha=hashlib.sha1(
                        f"{project}-{stream // 6}".encode(), usedforsecurity=False
                    ).hexdigest(),
                    build_url=f"https://ci.example.org/{project}/builds/{build}",
                    started_at=start.isoformat(),
                    ended_at=end.isoformat(),
                    labels={"source": "synthetic"},
                    tests=tests,
                )
                save_run(conn, run, rules)
        if offset % 1000 == 0:
            print(f"Seeded {min(offset + 100, count):,} of {count:,} runs", flush=True)
    print(f"Created {count:,} runs / {count * size:,} results")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=360)
    parser.add_argument("--tests", type=int, default=240)
    args = parser.parse_args()
    if args.runs <= 0 or not 1 <= args.tests <= MAX_TESTS:
        parser.error("Invalid size")
    generate(args.runs, args.tests)
