"""Measure complete database service calls, including result materialization."""

import argparse
import math
from statistics import median
from time import perf_counter

from sqlalchemy import func, select

from app.config import database_url
from app.db import database, results, runs
from app.queries import Filters, choices, overview, run_detail, run_list, signals


def benchmark(repeats: int) -> None:
    engine = database(database_url())
    with engine.connect() as conn:
        count = conn.scalar(select(func.count()).select_from(runs))
        total = conn.scalar(select(func.count()).select_from(results))
        print(f"{engine.dialect.name}: {count:,} runs, {total:,} results. Warm cache, n={repeats}")
        sample = conn.execute(select(runs).order_by(runs.c.failed.desc()).limit(1)).mappings().one()
        scope = Filters(
            project=sample["project"],
            branch=sample["branch"],
            environment=sample["environment"],
            start=sample["week"],
            end=sample["day"],
            bucket="week",
        )
        all_runs = Filters()
        checks = {
            "Overview page": lambda: (
                overview(conn, all_runs),
                choices(conn),
                run_list(conn, all_runs, 5),
            ),
            "Filtered weekly": lambda: overview(conn, scope),
            "Runs": lambda: run_list(conn, all_runs),
            "Run detail": lambda: run_detail(conn, sample["id"], 1),
            "Regressions": lambda: signals(conn, all_runs),
            "Flaky (10)": lambda: signals(conn, Filters(kind="flaky")),
        }
        over = []
        for name, check in checks.items():
            check()
            times = []
            for _ in range(repeats):
                start = perf_counter()
                check()
                times.append(1000 * (perf_counter() - start))
            p95 = sorted(times)[math.ceil(0.95 * repeats) - 1]
            print(f"{name:18} median={median(times):7.2f} ms p95={p95:7.2f} ms", flush=True)
            if p95 >= 300:
                over.append(name)
        if over:
            raise SystemExit(f"Exceeded 300 ms p95: {over}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=30)
    benchmark(parser.parse_args().repeats)
