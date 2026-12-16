"""GitHub Actions JUnit upload using only the standard library."""

import json
from datetime import UTC, datetime
from os import environ as env
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


def main() -> None:
    endpoint = env["PULSE_URL"].rstrip("/")
    if not endpoint.startswith("https://"):
        raise ValueError("Use HTTPS for PULSE_URL")
    metadata = dict(
        project=env["PULSE_PROJECT"],
        branch=env["GITHUB_REF_NAME"],
        commit_sha=env["GITHUB_SHA"],
        environment="ci",
        build_id=f"{env['GITHUB_RUN_ID']}-{env['GITHUB_RUN_ATTEMPT']}",
        build_url=f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/actions/runs/{env['GITHUB_RUN_ID']}",
        started_at=env["STARTED_AT"],
        ended_at=datetime.now(UTC).isoformat(),
        labels=json.dumps({"workflow": env["GITHUB_WORKFLOW"]}),
    )
    request = Request(
        f"{endpoint}/api/runs?{urlencode(metadata)}",
        data=Path("junit.xml").read_bytes(),
        headers={"Content-Type": "application/xml", "X-API-Key": env["PULSE_KEY"]},
    )
    with build_opener(NoRedirect).open(request, timeout=30) as response:
        print(json.load(response))


if __name__ == "__main__":
    main()
