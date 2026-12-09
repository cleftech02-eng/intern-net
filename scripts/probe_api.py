"""Call every documented route once and write a status report.

Input bodies are intentionally empty. A route that needs data answers 4xx
before it changes anything, which is what a read-only review wants. A route
that answers 5xx is a real defect.

Usage:
    python -m scripts.probe_api --base-url http://127.0.0.1:8011 --output probe.md
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter

import httpx

SAMPLE_ID = "00000000-0000-0000-0000-000000000000"
METHODS = {"get", "post", "put", "patch", "delete"}


def fill(path: str) -> str:
    return re.sub(r"\{[^}]+\}", SAMPLE_ID, path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    # No credential is baked in. Export PROBE_EMAIL/PROBE_PASSWORD to run the
    # probe as a signed-in user; without them the routes answer 401.
    parser.add_argument("--email", default=os.environ.get("PROBE_EMAIL", ""))
    parser.add_argument("--password", default=os.environ.get("PROBE_PASSWORD", ""))
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    with httpx.Client(base_url=base, timeout=30) as client:
        login = None
        if args.email and args.password:
            login = client.post(
                "/api/v1/auth/login", json={"email": args.email, "password": args.password}
            )
        token = login.json()["tokens"]["access_token"] if login and login.status_code == 200 else ""
        headers = {"Authorization": f"Bearer {token}"} if token else {}

        health = client.get("/api/health")
        document = client.get("/openapi.json").json()

        rows: list[tuple[str, str, str, int, str]] = []
        for path, operations in sorted(document["paths"].items()):
            for method, operation in sorted(operations.items()):
                if method not in METHODS:
                    continue
                url = fill(path)
                note = ""
                try:
                    kwargs = {"headers": headers}
                    if method != "get":
                        kwargs["json"] = {}
                    response = client.request(method, url, **kwargs)
                    status = response.status_code
                    if status >= 500:
                        note = response.text[:160].replace("\n", " ")
                except Exception as exc:  # transport level failure
                    status = 0
                    note = f"{type(exc).__name__}: {exc}"
                rows.append((method.upper(), path, operation.get("tags", ["-"])[0], status, note))

    counts = Counter("2xx" if 200 <= s < 300 else "3xx" if 300 <= s < 400 else "4xx" if 400 <= s < 500 else "5xx" if s >= 500 else "transport" for _, _, _, s, _ in rows)
    problems = [row for row in rows if row[3] >= 500 or row[3] == 0]

    print(f"base_url: {base}")
    print(f"health: {health.status_code} {health.text}")
    print(f"login: {login.status_code if login else 'skipped (no credentials)'}")
    print(f"routes: {len(rows)}")
    for key in ("2xx", "3xx", "4xx", "5xx", "transport"):
        print(f"  {key}: {counts.get(key, 0)}")
    for method, path, tag, status, note in problems:
        print(f"  PROBLEM {status} {method} {path} {note}")

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(f"# Endpoint probe\n\n- base URL: `{base}`\n")
            handle.write(f"- health: {health.status_code}\n")
            handle.write(f"- login: {login.status_code if login else 'skipped'}\n")
            handle.write(f"- routes called: {len(rows)}\n\n")
            handle.write("| method | path | tag | status |\n| --- | --- | --- | --- |\n")
            for method, path, tag, status, _ in rows:
                handle.write(f"| {method} | `{path}` | {tag} | {status} |\n")
            handle.write("\n## Counts\n\n")
            for key in ("2xx", "3xx", "4xx", "5xx", "transport"):
                handle.write(f"- {key}: {counts.get(key, 0)}\n")
            if problems:
                handle.write("\n## Problems\n\n")
                for method, path, _, status, note in problems:
                    handle.write(f"- {status} {method} `{path}` {note}\n")
        print(f"report: {args.output}")

    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
