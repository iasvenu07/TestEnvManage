import argparse
import hashlib
import os
import secrets


def init_env() -> None:
    from pathlib import Path

    path = Path(__file__).resolve().parent.parent / ".env"
    try:
        fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
    except FileExistsError:
        return
    with os.fdopen(fd, "w") as f:
        for name in ("DASHBOARD_PASSWORD", "POSTGRES_PASSWORD"):
            print(f"{name}={secrets.token_urlsafe(32)}", file=f)


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-env")
    commands.add_parser("reclassify")
    for name in ("key", "revoke"):
        commands.add_parser(name).add_argument("project")
    args = parser.parse_args()
    if args.command == "init-env":
        init_env()
        return
    from pydantic import TypeAdapter
    from sqlalchemy import delete

    from app.config import database_url
    from app.db import database, keys
    from app.ingest import reclassify
    from app.rules import load_rules
    from app.schemas import Project

    engine = database(database_url())
    with engine.begin() as conn:
        if args.command == "reclassify":
            print(f"Reclassified {reclassify(conn, load_rules())} failures")
            return
        project = TypeAdapter(Project).validate_python(args.project)
        if args.command == "revoke":
            conn.execute(delete(keys).where(keys.c.project == project))
            return
        token = secrets.token_urlsafe(32)
        conn.execute(
            keys.insert().values(project=project, digest=hashlib.sha256(token.encode()).hexdigest())
        )
    print(token)


if __name__ == "__main__":
    main()
