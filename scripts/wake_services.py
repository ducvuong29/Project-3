#!/usr/bin/env python3
"""Demo-readiness checklist: ping Supabase, Qdrant and the local API; PASS/FAIL per dependency.

Reads URLs and keys from the environment (``--env-file`` supplies defaults,
real environment variables win). Every ping has a short timeout, so one hung
dependency cannot stall the check. Exits non-zero when any check fails.

    python scripts/wake_services.py --env-file <dotenv> [--report reports/demo-check-<date>.md]
        [--recover]

``--report`` writes a markdown record (UTC time, git HEAD, manifest hash, every line).
``--recover`` runs only when Supabase and Qdrant answered: ``sync_check --version dev``; if that exits
non-zero, ``rebuild_index --version dev`` (same collections, never a new one) and
``sync_check`` again. A failing step stops the recovery. Secrets stay in the environment and
are never printed or written.
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import os
import re
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

TIMEOUT_SECONDS = 8.0
STEP_TIMEOUT_SECONDS = 900.0
ROOT = Path(__file__).resolve().parents[1]
HINTS = {
    "supabase": "check the dev project is not paused in the Supabase dashboard, then re-run",
    "qdrant": "resume the cluster in the Qdrant Cloud console, then re-run",
    "api": "start the API: cd api && uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8080",
}
_PY = ["uv", "run", "--locked", "--project", "api", "python"]
RECOVERY_STEPS = (
    ("sync_check", [*_PY, "scripts/sync_check.py", "--version", "dev"]),
    ("rebuild_index", [*_PY, "scripts/rebuild_index.py", "--version", "dev"]),
    ("sync_check (after rebuild)", [*_PY, "scripts/sync_check.py", "--version", "dev"]),
)
# (exit code, last stderr line) of one recovery command
StepRunner = Callable[[Sequence[str], Mapping[str, str]], tuple[int, str]]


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
    """One ``PASS name`` / ``FAIL name: reason`` line for one dependency."""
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
    return f"PASS {dependency.name}"


def _git_head() -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else "unknown"


def _manifest_sha256() -> str:
    try:
        return hashlib.sha256((ROOT / "corpus" / "manifest.csv").read_bytes()).hexdigest()
    except OSError:
        return "unavailable"


def _scrub(text: str) -> str:
    text = re.sub(r"[a-z][a-z0-9+.-]*://\S+", "<url>", text, flags=re.IGNORECASE)
    return re.sub(r"(?i)((?:password|api[-_]?key|token|secret)\S*\s*[=:]\s*)\S+", r"\1<redacted>", text)


def run_step(command: Sequence[str], env: Mapping[str, str]) -> tuple[int, str]:
    """Run one recovery command; output is captured, only the last stderr line is kept."""
    try:
        result = subprocess.run(
            list(command), cwd=ROOT, env=dict(env), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=STEP_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, type(exc).__name__
    lines = [line for line in result.stderr.splitlines() if line.strip()]
    return result.returncode, (_scrub(lines[-1])[:200] if lines else "")


def recover(env: Mapping[str, str], step_runner: StepRunner = run_step) -> list[tuple[str, int, str]]:
    """sync_check -> rebuild_index only when out of sync -> sync_check, on the ``dev`` collections."""
    results: list[tuple[str, int, str]] = []
    for index, (name, command) in enumerate(RECOVERY_STEPS):
        if index > 0 and results[0][1] == 0:
            break  # already in sync: nothing to rebuild
        code, note = step_runner(command, env)
        results.append((name, code, note))
        if code != 0 and index > 0:
            break  # a failed rebuild or final check stops the recovery
    return results


def _format_report(
    moment: datetime,
    head: str,
    manifest_sha: str,
    lines: list[str],
    hints: list[str],
    steps: list[tuple[str, int, str]] | None,
    exit_code: int,
) -> str:
    stamp = moment.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    out = [
        "# Demo readiness check",
        "",
        f"- UTC: {stamp}",
        f"- git HEAD: {head}",
        f"- corpus/manifest.csv sha256: {manifest_sha}",
        f"- exit code: {exit_code}",
        "",
        "## Checks",
        "",
        "```",
        *lines,
        "```",
        *hints,
    ]
    if steps is not None:
        out += ["", "## Recovery (dev collections)", ""]
        out += [f"- {name}: exit {code}" + (f" ({note})" if note else "") for name, code, note in steps] or [
            "- not run"
        ]
    return "\n".join(out) + "\n"


def run(
    env: Mapping[str, str],
    timeout: float = TIMEOUT_SECONDS,
    *,
    report: Path | None = None,
    do_recover: bool = False,
    step_runner: StepRunner = run_step,
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> int:
    """Print one line per dependency; non-zero when any check (or the recovery) fails."""
    results = [ping(dependency, timeout=timeout) for dependency in dependencies(dict(env))]
    for line in results:
        print(line)
    hints = []
    for dependency, line in zip(dependencies(dict(env)), results):
        if line.startswith("FAIL ") and dependency.name in HINTS:
            hints.append(f"HINT {dependency.name}: {HINTS[dependency.name]}")
    for hint in hints:
        print(hint)
    exit_code = 0 if all(line.startswith("PASS ") for line in results) else 1

    steps: list[tuple[str, int, str]] | None = None
    if do_recover:
        if results[0].startswith("PASS ") and results[1].startswith("PASS "):
            steps = recover(env, step_runner)
            for name, code, _ in steps:
                line = f"{'PASS' if code == 0 else 'FAIL'} recover {name}: exit {code}"
                print(line)
            if not steps or steps[-1][1] != 0:
                exit_code = 1
        else:
            steps = []
            line = "FAIL recover: skipped, supabase and qdrant must both PASS"
            print(line)
            exit_code = 1
    if report is not None:
        text = _format_report(now(), _git_head(), _manifest_sha256(), results, hints, steps, exit_code)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(text, encoding="utf-8", newline="\n")
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file",
        type=Path,
        help="read KEY=VALUE pairs from this file (environment variables win)",
    )
    parser.add_argument("--report", type=Path, help="write a markdown record of this check")
    parser.add_argument(
        "--recover",
        action="store_true",
        help="after the pings: sync_check dev, rebuild_index dev only if out of sync, sync_check again",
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
    return run(env, report=args.report, do_recover=args.recover)


if __name__ == "__main__":
    sys.exit(main())
