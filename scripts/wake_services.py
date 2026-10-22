#!/usr/bin/env python3
"""Ping Supabase, Qdrant and the deployed API; one line per dependency.

Reads URLs and keys from the environment (``--env-file`` supplies defaults,
real environment variables win). Every ping has a short timeout, so one hung
dependency cannot stall the check. Exits non-zero when any ping fails.

    python scripts/wake_services.py --env-file .env
"""

from __future__ import annotations

import argparse
import http.client
import os
import socket
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

TIMEOUT_SECONDS = 8.0


@dataclass(frozen=True)
class Dependency:
    name: str
    url: str
    headers: tuple[tuple[str, str], ...] = ()


def load_env_file(path: Path) -> dict[str, str]:
    """KEY=VALUE pairs from a dotenv-style file; blanks and comments ignored."""
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key.strip()] = value
    return values


def _first(env: dict[str, str], *names: str) -> str:
    for name in names:
        value = env.get(name, "")
        if value:
            return value
    return ""


def dependencies(env: dict[str, str]) -> list[Dependency]:
    """The three demo-readiness dependencies, in report order."""
    supabase_url = _first(env, "SUPABASE_URL", "SUPABASE_DEV_URL").rstrip("/")
    supabase_key = _first(env, "SUPABASE_ANON_KEY", "SUPABASE_DEV_ANON_KEY")
    qdrant_url = _first(env, "QDRANT_URL").rstrip("/")
    qdrant_key = _first(env, "QDRANT_API_KEY")
    api_url = (_first(env, "API_URL", "API_BASE_URL") or "http://localhost:8080").rstrip("/")
    return [
        Dependency(
            "supabase",
            f"{supabase_url}/auth/v1/health" if supabase_url else "",
            (("apikey", supabase_key),) if supabase_key else (),
        ),
        Dependency(
            "qdrant",
            f"{qdrant_url}/collections" if qdrant_url else "",
            (("api-key", qdrant_key),) if qdrant_key else (),
        ),
        Dependency("api", f"{api_url}/healthz"),
    ]


def ping(dependency: Dependency, timeout: float = TIMEOUT_SECONDS) -> str:
    """One ``OK name`` / ``FAIL name: reason`` line for one dependency."""
    if not dependency.url:
        return f"FAIL {dependency.name}: URL not set"
    try:
        request = urllib.request.Request(dependency.url, headers=dict(dependency.headers))
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
    except urllib.error.HTTPError as exc:
        return f"FAIL {dependency.name}: HTTP {exc.code}"
    except (TimeoutError, socket.timeout):
        return f"FAIL {dependency.name}: timeout"
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            return f"FAIL {dependency.name}: timeout"
        return f"FAIL {dependency.name}: {exc.reason}"
    except (ValueError, http.client.HTTPException) as exc:
        return f"FAIL {dependency.name}: {exc}"
    except OSError as exc:
        return f"FAIL {dependency.name}: {exc}"
    if status != 200:
        return f"FAIL {dependency.name}: HTTP {status}"
    return f"OK {dependency.name}"


def run(env: dict[str, str], timeout: float = TIMEOUT_SECONDS) -> int:
    """Print one line per dependency; non-zero when any dependency fails."""
    results = [ping(dependency, timeout=timeout) for dependency in dependencies(env)]
    for line in results:
        print(line)
    return 0 if all(line.startswith("OK ") for line in results) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file",
        type=Path,
        help="read KEY=VALUE pairs from this file (environment variables win)",
    )
    args = parser.parse_args(argv)

    env = dict(os.environ)
    if args.env_file is not None:
        if not args.env_file.is_file():
            print(f"FAIL env-file: {args.env_file} not found")
            return 1
        try:
            file_env = load_env_file(args.env_file)
        except UnicodeDecodeError as exc:
            print(f"FAIL env-file: {args.env_file}: {exc}")
            return 1
        env = {**file_env, **{key: value for key, value in env.items() if value}}
    return run(env)


if __name__ == "__main__":
    sys.exit(main())
