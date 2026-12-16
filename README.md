# TestPulse | Test management dashboard

TestPulse turns CI results into a dashboard for quality engineers. Submit JSON or JUnit XML, compare pass rates across projects, and drill into the failed tests behind a trend. Test health separates regressions, new failures, fixes and flaky results within comparable build histories.

**42 tests passed on each database** · **5 million synthetic results per database** · **121.57 ms** slowest measured p95 across six query paths. [Benchmark details](#benchmark)

![TestPulse overview with synthetic results](docs/overview.png)

## Try it in two minutes

Requires Python 3.12+, SQLite 3.35+ and Make. Run from the repository root. Override the interpreter with `make setup PYTHON=python3` if needed.

```sh
make setup
make demo
```

Open http://127.0.0.1:9000 and sign in with `DASHBOARD_PASSWORD` from the generated local `.env`. Setup preserves an existing file. The demo seeds a separate `demo.db` with 360 runs and 86,400 test results on first launch. Switch the trend metric, open a failed build, then check **Test health → Flaky tests**.

Stop with Ctrl+C. Use **`make run`** for your own data in `dashboard.db`. Both commands use loopback HTTP for development. Do not serve the repository with a static file server, which could expose credentials and databases. The original HTML exercise is separate from this app.

### PostgreSQL with Docker Compose

```sh
make env
docker compose up --build -d --wait
curl -fsS http://127.0.0.1:9000/health
```

Compose migrates PostgreSQL before startup, runs the app as a non-root user, binds only the app to loopback and retains data in a named volume. Stop it with `docker compose stop`. The app and the local development server share port 9000, so run one at a time. For a build behind a private TLS proxy, the Dockerfile accepts an optional BuildKit secret named `ca_bundle` containing a trusted CA bundle.

## Submit a run

For the local `make run` database, generate a random project key in a second terminal. Capture it when issued. The database stores only a SHA-256 digest and project scope.

```sh
export PULSE_KEY="$(.venv/bin/python -m app.cli key store)"
curl -fsS http://127.0.0.1:9000/api/runs \
  -H "X-API-Key: $PULSE_KEY" -H 'Content-Type: application/json' \
  --data-binary @examples/run.json
```

For Compose, obtain the key with `export PULSE_KEY="$(docker compose exec -T app python -m app.cli key store)"`. For the demo, prefix the Python command with `DATABASE_URL=sqlite:///demo.db`. Revoke all keys for a project with `.venv/bin/python -m app.cli revoke store` against the same database.

**JSON** accepts one object like [examples/run.json](examples/run.json). **JUnit** accepts the raw XML file with URL-encoded metadata in the query string. Both formats use the same strict model. A valid first submission returns HTTP 201 with the run ID and `created: true`. Retrying the same project and build ID returns 200 with the original ID and `created: false`. The first committed payload wins. Give a rerun a different build ID to record another observation.

```sh
curl -fsS 'http://127.0.0.1:9000/api/runs?project=store&build_id=ci-824&branch=main&commit_sha=a11ce43&environment=qa&build_url=https%3A%2F%2Fci.example.org%2F824&started_at=2026-03-02T12:00:00Z&ended_at=2026-03-02T12:01:00Z' \
  -H "X-API-Key: $PULSE_KEY" -H 'Content-Type: application/xml' \
  --data-binary @examples/junit.xml
```

| Field | Contract |
|---|---|
| project, build_id | Project slug up to 80 characters, build ID string up to 128 |
| branch, environment, commit_sha | Up to 150 and 60 characters, SHA of 7–64 hex digits |
| build_url | HTTP(S), no credentials, up to 2,048 characters |
| started_at, ended_at | ISO 8601 with a timezone, end at or after start |
| labels | Optional map of up to 32 string pairs, keys up to 60 and values up to 250 characters. For XML encode the JSON object as a query value |
| tests | Required JSON array, up to 10,000 tests. For XML, each `testcase` in `testsuite` or `testsuites` maps to one test |
| name, status | Required name up to 400 characters and one of `passed`, `failed`, `skipped`, `error` |
| suite, classname, duration | Optional strings up to 200 and 250 characters, duration in seconds from 0 to 604,800, default 0 |
| message, exception_type, stack_trace | Optional strings up to 8,192, 250 and 65,536 characters |

JUnit maps `time` to seconds, the innermost suite name to `suite`, and outcome elements to status. Missing outcome means passed. Failure and error attributes provide message and type, and element text supplies the trace. Actual test cases determine totals. Include parameter IDs in test names so each suite, class and name tuple is unique in a run.

### GitHub Actions upload

Copy [examples/submit.py](examples/submit.py) to the sending repository. Set the HTTPS dashboard origin in the Actions variable `PULSE_URL` and the project key in the secret `PULSE_KEY`. Add these steps after installing the test dependencies. The standard-library Python uploader includes the workflow, SHA, branch, build link and attempt number.

```yaml
- name: Run tests
  run: |
    echo "STARTED_AT=$(date -u +%FT%TZ)" >> "$GITHUB_ENV"
    python -m pytest --junitxml=junit.xml
- name: Upload results even when tests fail
  if: always() && hashFiles('junit.xml') != ''
  env:
    PULSE_URL: ${{ vars.PULSE_URL }}
    PULSE_KEY: ${{ secrets.PULSE_KEY }}
    PULSE_PROJECT: store
  run: python examples/submit.py
```

## Reading results

**Pass rate** is `100 × passed / (total − skipped)`. Failures include errors. Zero tests and all-skipped runs have no defined rate, shown as a dash or JSON null. Aggregates sum counts before dividing, so large and small runs carry their actual weight. The two example uploads yield two passes in five executed tests, or 40%, with one skipped.

Trends use the UTC start date and Monday-based weeks. Only buckets with runs appear. Duration is mean wall-clock time from start to end, including parallel jobs only once. Filters apply before grouping or ranking. Latest means greatest start time with run ID as tie-breaker, separately per project, branch and environment.

| Test health | Definition |
|---|---|
| Regression | Passed previously, now failed or errored |
| New failure | Absent or skipped previously, now failed or errored. Includes the first run |
| Fixed | Previously failed or errored, now passed |
| Flaky | Passed and failed or errored within the last N comparable runs, including same-commit retries. Default 10, range 2–50. May overlap another signal |

### Read API

Use the signed eight-hour dashboard cookie or `Authorization: Bearer` with the dashboard password. All read credentials cover all projects. A CI key can only submit.

| GET | Returns |
|---|---|
| `/api/overview` | Weighted totals, per-project summaries, trend series, categories |
| `/api/runs` | Latest runs and summary counts |
| `/api/runs/{id}` | Run metadata, totals and failed/error rows including traces |
| `/api/signals` | Test health with `kind=regression`, `new`, `fixed` or `flaky` and optional `window` |

Use `project`, `branch`, `environment`, inclusive `start` and `end` (YYYY-MM-DD), and `bucket=day` or `week`. Lists use `page` starting at 1 with 20 rows and `has_next`. Detail uses the run ID and page. API errors carry `status_code`, `code`, `message`, `details` (up to 25 field errors) and `request_id`. Match `X-Request-ID` to JSON request logs without logging request bodies, keys or traces.

## Failure rules

[rules.yml](rules.yml) is an ordered list. The first case-insensitive substring match in either message or exception type wins. Timeout, Network/Connection, Element Not Found, Environment/Setup and Assertion are built in. Unmatched failures become Unknown. Literal matching avoids running arbitrary regexes over incoming text.

For example, put this before Network/Connection to give database disconnects priority.

```yaml
- category: Database
  terms: [database connection, deadlock detected, operationalerror]
```

Rules load at startup. Pause writers, run `.venv/bin/python -m app.cli reclassify` and restart to apply changed rules to history and future runs. The command batches updates and replaces category summaries in one transaction. Rebuild the Compose image after editing the bundled YAML.

## Architecture

```mermaid
flowchart LR
    CI[CI runners] -->|JSON or JUnit| API[FastAPI auth and limits]
    API --> V[Shared Pydantic validation]
    YAML[Ordered YAML rules] --> C[Categorization]
    V --> C
    C -->|Atomic bulk insert| DB[(SQLite or PostgreSQL)]
    DB -->|Run and category summaries| Q[SQLAlchemy queries]
    DB -->|Indexed recent tests| Q
    Q --> R[Authenticated read routes]
    R --> UI[Jinja and local Chart.js]
    R --> JSON[JSON reports]
```

### Design decisions and trade-offs

FastAPI fits an ingestion-heavy service because request validation and typed Python models share the same contract. Jinja covers the dashboard without a frontend build or separate SPA. Django would provide a ready-made admin for complex user management. Here a CLI for keys and rules keeps administration small.

- A database unique constraint and conflict-safe insert handle concurrent retries. Bulk inserts and stored counts trade extra write work for predictable reads. Overview queries never read the raw results table.
- SQLite keeps development simple. PostgreSQL supports concurrent writers and uses indexed lateral lookups to select the latest N runs per stream. The health query requests 16 MiB of transaction-local work memory per sort or hash operation. SQLite uses partitioned window functions.
- Versioned Alembic migrations define the schema. Use `.venv/bin/alembic upgrade head` on an existing deployment before serving traffic. For multiple instances run migrations once as a release step.

### Security and deployment

- Supply `DATABASE_URL` using the `postgresql+psycopg` driver and a high-entropy `DASHBOARD_PASSWORD` of at least 24 characters through the environment. Local setup generates random values in an ignored mode-0600 `.env`, including a URL-safe `POSTGRES_PASSWORD` for Compose. Use a secret manager for deployment.
- Terminate HTTPS at a trusted proxy and set **`COOKIE_SECURE=true`**. Local Make and Compose commands permit loopback HTTP. The signed cookie is HttpOnly and SameSite Strict. Restrict direct network access and redact query strings in proxy logs.
- Ingestion accepts raw JSON up to 8 MiB or XML up to 5 MiB, with a 16 KiB metadata query limit. Configure the proxy accordingly. DefusedXML rejects DTDs, entities and external references. Bound fields, SQL parameters, Jinja autoescaping and a same-origin content policy protect downstream views. Redact secrets in CI logs before submission.
- Fixed-minute limits per worker are 120 submissions per IP, 60 per project and 10 login attempts per IP. HTTP 429 includes Retry-After. Configure trusted proxy forwarding and a shared gateway limiter for replicated workers.

## Verification

```sh
make lint
make test
.venv/bin/alembic check
make benchmark
```

The [CI workflow](.github/workflows/ci.yml) runs on pushes and pull requests and enforces Ruff, migration consistency and a 90% coverage floor. Set `TEST_DATABASE_URL` to run pytest on an isolated PostgreSQL instance with schema creation privileges. Each test gets a temporary SQLite file or PostgreSQL schema.

Local Python 3.12.14 runs passed **42 tests** on each backend. Coverage including branches was **97.21% SQLite** and **98.53% PostgreSQL** for the application package excluding the CLI and startup module. Tests include concurrent retry, XXE, size limits, incorrect keys, escaping, date boundaries, rule order, recomputation, regression detection and ingest-to-read checks.

## Benchmark

Measured on Linux with four CPU cores available, 32 GiB memory limit, SQLite 3.53.1 and a local PostgreSQL 17.12 container. Each database held **10,000 runs × 500 tests = 5,000,000 results**, four projects and twelve project/branch/environment streams over roughly 30 days. Values are milliseconds, median / nearest-rank p95 across 30 serial samples after one warm-up per query path.

| Query | SQLite | PostgreSQL |
|---|---:|---:|
| Overview including filter options and recent runs | 32.74 / 40.80 | 35.40 / 48.34 |
| Filtered weekly overview | 1.43 / 2.65 | 5.58 / 11.57 |
| Run list | 0.30 / 0.43 | 0.99 / 1.86 |
| Failure detail | 0.41 / 0.81 | 1.82 / 2.57 |
| Regressions | 36.28 / 38.67 | 26.14 / 34.10 |
| Flaky tests, last 10 | 111.28 / 120.51 | 91.40 / 121.57 |

The script times query execution and result materialization on an open connection. Setup, HTTP, template rendering, cold caches, concurrent traffic and deep pagination are outside this measurement. Lists use page one. The filtered sample uses a high-failure run's project, stream and week through its start date. The script exits unsuccessfully at p95 ≥ 300 ms.

`make benchmark` prints the temporary SQLite path and leaves it for inspection. To reproduce on PostgreSQL, export `DATABASE_URL` for an empty disposable database, then run the following commands. The generator refuses to seed a populated runs table.

```sh
.venv/bin/alembic upgrade head
.venv/bin/python -m scripts.generate --runs 10000 --tests 500
.venv/bin/python -m scripts.benchmark --repeats 30
```

## Resume bullets

- Built a FastAPI test reporting pipeline and validated ingestion at 10,000 synthetic builds and 5 million test outcomes on each of two database engines.
- Delivered a PostgreSQL overview at 48.34 ms p95 across 30 warm-cache samples by storing per-run counts and category summaries.
- Detected regressions at 34.10 ms p95 and flaky tests at 121.57 ms p95 across 12 PostgreSQL build streams using indexed recent-run queries.

## File tree

<details>
<summary>All source, examples and checked-in assets</summary>

```text
project3/
├── .dockerignore
├── .github/workflows/ci.yml
├── .gitignore
├── Dockerfile
├── Makefile
├── README.md
├── alembic.ini
├── app/
│   ├── __init__.py
│   ├── cli.py
│   ├── config.py
│   ├── db.py
│   ├── ingest.py
│   ├── main.py
│   ├── queries.py
│   ├── rules.py
│   ├── schemas.py
│   ├── security.py
│   ├── static/
│   │   ├── app.js
│   │   ├── mark.svg
│   │   ├── style.css
│   │   └── vendor/
│   │       ├── Chart-LICENSE.md
│   │       ├── Inter-LICENSE.txt
│   │       ├── chart.js
│   │       └── inter.woff2
│   ├── templates/
│   │   ├── _pages.html
│   │   ├── _runs.html
│   │   ├── base.html
│   │   ├── detail.html
│   │   ├── icons.html
│   │   ├── login.html
│   │   ├── overview.html
│   │   ├── runs.html
│   │   └── signals.html
│   └── web.py
├── docker-compose.yml
├── docs/overview.png
├── examples/
│   ├── junit.xml
│   ├── run.json
│   └── submit.py
├── index (3).html
├── migrations/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/6a3b5ed3b746_initial.py
├── pyproject.toml
├── requirements-dev.txt
├── requirements.txt
├── rules.yml
├── scripts/
│   ├── __init__.py
│   ├── benchmark.py
│   └── generate.py
├── style.js
└── tests/
    ├── conftest.py
    ├── test_ingest.py
    ├── test_reporting.py
    └── test_web.py
```

Chart.js 4.5.1 and Inter Latin variable from Fontsource 5.2.8 are served locally with their licenses. No Node.js build is required.

</details>

## Known limitations and next steps

- A shared dashboard password grants read access to all projects. Add SSO, project roles and audit trails for multi-team use.
- The flaky signal flags mixed outcomes across the window and can include intentional code changes. Add same-SHA confidence scoring to prioritize retries.
- More streams, longer windows and concurrent readers can increase latency. Load-test the actual deployment, add retention policies and move rate limits to a shared store before scaling out.
