import pytest
from sqlalchemy import event

from app.ingest import reclassify, save_run
from app.queries import Filters, overview, pass_rate, run_list, signals
from app.rules import Rule, classify, load_rules
from app.schemas import Run


@pytest.mark.parametrize(
    ("counts", "wanted"),
    [
        ((0, 0, 0), None),
        ((0, 4, 4), None),
        ((1, 3, 1), 50),
        ((3, 4, 1), 100),
        ((0, 1, 0), 0),
        ((2, 3, 0), 66.67),
    ],
)
def test_rate(counts, wanted) -> None:
    assert pass_rate(*counts) == wanted


def test_grouping(engine, run) -> None:
    with engine.begin() as conn:
        for patch in [
            {},
            dict(
                build_id="43",
                tests=[dict(name="ok", status="passed")],
                ended_at="2026-03-02T12:02:00Z",
            ),
            dict(
                project="another",
                branch="dev",
                environment="stage",
                started_at="2026-03-03T00:30:00+02:00",
                ended_at="2026-03-03T00:31:00+02:00",
            ),
            dict(
                build_id="44",
                tests=[],
                started_at="2026-03-04T00:00:00Z",
                ended_at="2026-03-04T00:00:01Z",
            ),
            dict(
                build_id="45",
                tests=[dict(name="skip", status="skipped")],
                started_at="2026-03-09T00:00:00Z",
                ended_at="2026-03-09T00:00:00Z",
            ),
        ]:
            save_run(conn, Run.model_validate(run | patch), load_rules())
        all_data = overview(conn, Filters())
        assert [r["runs"] for r in all_data["trend"]] == [3, 1, 1]
        assert [p["pass_rate"] for p in all_data["projects"]] == [33.33, 50]
        assert all_data["summary"]["pass_rate"] == 42.86
        weekly = overview(conn, Filters(bucket="week"))["trend"]
        assert [(w["date"], w["runs"]) for w in weekly] == [("2026-03-02", 4), ("2026-03-09", 1)]
        filtered = overview(
            conn,
            Filters(
                start="2026-03-02",
                end="2026-03-02",
                branch="main",
                project="store",
                environment="qa",
            ),
        )
        day = filtered["trend"][0]
        assert day["avg_duration"] == 90 and day["failures"] == 2 and day["pass_rate"] == 50
        assert filtered["summary"]["runs"] == 2
        assert run_list(conn, Filters(page=2), size=2)["has_next"]
        assert not run_list(conn, Filters(page=3), size=2)["has_next"]
        assert overview(conn, Filters(start="2026-03-10"))["summary"]["pass_rate"] is None


def test_rollup_does_not_read_raw_results(engine) -> None:
    statements = []
    event.listen(
        engine, "before_cursor_execute", lambda conn, cursor, stmt, *_: statements.append(stmt)
    )
    with engine.connect() as conn:
        overview(conn, Filters())
    assert len(statements) == 4
    assert all("results" not in stmt for stmt in statements)


def test_rules_and_recompute(engine, run) -> None:
    rules = load_rules()
    assert classify(rules, "assert failed", "Timeout") == "Timeout"
    assert classify(rules[::-1], "assert failed", "Timeout") == "Assertion"
    assert classify(rules, "glitch", "Mystery") == "Unknown"
    with engine.begin() as conn:
        save_run(conn, Run.model_validate(run), rules)
        changed = [Rule(category="Custom", terms=["wrong", "dns"])]
        assert reclassify(conn, changed) == 2
        assert overview(conn, Filters())["categories"] == [dict(category="Custom", count=2)]


def test_changes_and_flakes(engine, run) -> None:
    with engine.begin() as conn:
        for i, states in enumerate(
            [
                dict(old="passed", gone="passed"),
                dict(
                    old="failed", reg="passed", fixed="error", unstable="failed", ignored="skipped"
                ),
                dict(
                    old="failed",
                    reg="error",
                    fixed="passed",
                    unstable="failed",
                    ignored="failed",
                    new="failed",
                ),
            ]
        ):
            tests = [dict(name=name, status=status) for name, status in states.items()]
            save_run(conn, Run.model_validate(dict(run, build_id=str(i), tests=tests)), [])
        save_run(
            conn,
            Run.model_validate(
                dict(run, branch="other", tests=[dict(name="old", status="passed")])
            ),
            [],
        )

        def names(kind: str, window: int = 10) -> set[str]:
            data = signals(conn, Filters(kind=kind, window=window))
            return {row["name"] for row in data["rows"]}

        assert names("regression") == {"reg"}
        assert names("fixed") == {"fixed"}
        assert names("new") == {"new", "ignored"}
        assert names("flaky") == {"reg", "fixed", "old"}
        assert names("flaky", 2) == {"reg", "fixed"}
