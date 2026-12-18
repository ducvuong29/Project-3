#!/usr/bin/env python3
"""Demo fallback snapshot of the dev data, its checksum check, and a restore drill (Story 4.7a).

    uv run --locked --project api python scripts/demo_snapshot.py snapshot --out <dir-outside-repo>
    uv run --locked --project api python scripts/demo_snapshot.py verify <snapshot-dir>
    bash scripts/local_eval.sh uv run --locked --project api python scripts/demo_snapshot.py drill <snapshot-dir>

``snapshot`` writes ``<out>/<UTC date>/``: ``app_tables.sql`` (data-only dump of the corpus tables,
never ``auth.*``), ``pdfs/`` (bucket objects under ``documents/``), ``manifest.csv``,
``snapshot.json`` (provenance) and ``SHA256SUMS``. It needs the local Supabase stack running
(``pg_dump`` runs inside its DB container) and refuses an ``--out`` inside the repo; a failed run
deletes the partial snapshot. ``verify`` re-hashes every file listed in ``SHA256SUMS``.
``drill`` restores the dump into the LOCAL stack (refuses a non-localhost ``DATABASE_URL`` and a
local DB that already holds corpus rows), runs ``rebuild_index --version test`` and
``sync_check --version test``, then asks one smoke question of the API at ``--api-url`` and writes a
report under ``reports/``.

Environment (names only; values are never printed): DATABASE_URL, SUPABASE_URL,
SUPABASE_SERVICE_ROLE_KEY, STORAGE_BUCKET (snapshot); QDRANT_URL, QDRANT_API_KEY, EVAL_KEY and
EVAL_JWT or EVAL_EMAIL + EVAL_PASSWORD + SUPABASE_ANON_KEY (drill).

Exit codes: 0 ok, 1 a step failed or a checksum mismatched, 2 bad usage or a refused precondition.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from local_eval_seed import DB_CONTAINER, TABLES, scrub  # noqa: E402

SCRIPT = "demo_snapshot"
SUMS_FILE = "SHA256SUMS"
DUMP_FILE = "app_tables.sql"
REQUIRED_ENTRIES = (DUMP_FILE, "manifest.csv", "snapshot.json")
DEFAULT_BUCKET = "rag-corpus-store"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
STEP_TIMEOUT_SECONDS = 1800.0
_PY = ["uv", "run", "--locked", "--project", "api", "python"]


class StepError(Exception):
    """A snapshot or drill step failed; the message is safe to print."""


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso_z(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _git_head() -> str:
    try:
        result = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=10)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else "unknown"


def is_local_dsn(dsn: str) -> bool:
    try:
        parsed = urlparse(dsn)
        return (parsed.hostname or "") in LOCAL_HOSTS and "," not in parsed.netloc and not re.search(
            r"(^|&)(host|hostaddr)=", parsed.query)
    except ValueError:
        return False


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
    except ValueError:
        return False
    return True


# --------------------------------------------------------------------------- #
# Docker-backed operations (injected in tests)
# --------------------------------------------------------------------------- #
def docker_dump(source_url: str, dest: Path) -> None:
    """Data-only ``pg_dump`` of the corpus tables, run inside the local DB container."""
    flags = " ".join(f"-t public.{table}" for table in TABLES)
    command = f'pg_dump "$SRC" --data-only --disable-triggers --no-owner --no-privileges {flags}'
    with open(dest, "wb") as handle:
        result = subprocess.run(["docker", "exec", "-e", "SRC", DB_CONTAINER, "bash", "-c", command],
                                env=dict(os.environ, SRC=source_url), stdout=handle,
                                stderr=subprocess.PIPE, timeout=STEP_TIMEOUT_SECONDS)
    if result.returncode != 0:
        detail = scrub(result.stderr.decode("utf-8", "replace"))[-400:]
        raise StepError(f"pg_dump failed (is the local stack running?): {detail}")


def local_row_counts() -> dict[str, int]:
    """Rows per corpus table in the local stack's DB."""
    sql = " union all ".join(f"select '{t}', count(*) from public.{t}" for t in TABLES)
    result = subprocess.run(["docker", "exec", DB_CONTAINER, "psql", "-U", "postgres", "-d", "postgres",
                             "-At", "-F", "|", "-c", sql], capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise StepError("local DB not reachable; is 'supabase start' running and migrated?")
    counts = {}
    for line in result.stdout.split():
        name, _, number = line.partition("|")
        counts[name] = int(number)
    return counts


def docker_restore(dump: Path) -> None:
    with open(dump, "rb") as handle:
        result = subprocess.run(["docker", "exec", "-i", DB_CONTAINER, "psql", "-v", "ON_ERROR_STOP=1", "-q", "--single-transaction",
                                 "-U", "supabase_admin", "-d", "postgres"], stdin=handle,
                                capture_output=True, timeout=STEP_TIMEOUT_SECONDS)
    if result.returncode != 0:
        raise StepError("restore failed: " + scrub(result.stderr.decode("utf-8", "replace"))[-400:])


def run_script(args: Sequence[str], env: Mapping[str, str]) -> tuple[int, str]:
    """Run a repo script under the api project; returns (exit code, last stderr line)."""
    try:
        result = subprocess.run([*_PY, *args], cwd=ROOT, env=dict(env), capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=STEP_TIMEOUT_SECONDS)
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, type(exc).__name__
    lines = [line for line in result.stderr.splitlines() if line.strip()]
    return result.returncode, scrub(lines[-1])[:200] if lines else ""


def default_store(env: Mapping[str, str]):
    sys.path.insert(0, str(ROOT / "api"))
    from adapters.object_store.supabase import connect

    return connect(env["SUPABASE_URL"], env["SUPABASE_SERVICE_ROLE_KEY"], env.get("STORAGE_BUCKET") or DEFAULT_BUCKET)


def default_smoke(env: Mapping[str, str], api_url: str, body: dict) -> str:
    """Ask one question over HTTP; returns the type of the last event (``final`` on success)."""
    sys.path.insert(0, str(ROOT / "eval"))
    sys.path.insert(0, str(ROOT / "api"))
    import httpx
    from runner import auth
    from runner.client import ask

    if env.get("EVAL_JWT"):
        tokens = auth.StaticToken(env["EVAL_JWT"])
    else:
        tokens = auth.SupabaseSession(url=env["SUPABASE_URL"], anon_key=env["SUPABASE_ANON_KEY"],
                                      email=env["EVAL_EMAIL"], password=env["EVAL_PASSWORD"])
    with httpx.Client(base_url=api_url, timeout=180.0) as client:
        events = ask(client, body, jwt=tokens.token(), eval_key=env.get("EVAL_KEY", ""))
    return str(getattr(events[-1], "type", "none")) if events else "none"


# --------------------------------------------------------------------------- #
# snapshot / verify
# --------------------------------------------------------------------------- #
def _write_sums(directory: Path) -> None:
    lines = []
    for path in sorted(p for p in directory.rglob("*") if p.is_file() and p.name != SUMS_FILE):
        lines.append(f"{sha256_file(path)}  {path.relative_to(directory).as_posix()}")
    (directory / SUMS_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def take_snapshot(
    out_root: Path,
    env: Mapping[str, str],
    *,
    store=None,
    dump: Callable[[str, Path], None] = docker_dump,
    now: Callable[[], datetime] = _utcnow,
    manifest: Path = ROOT / "corpus" / "manifest.csv",
    git_head: Callable[[], str] = _git_head,
) -> int:
    if _inside(out_root, ROOT):
        print(f"{SCRIPT}: refused: --out must be outside the repository", file=sys.stderr)
        return 2
    missing = [n for n in ("DATABASE_URL", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY") if not env.get(n)]
    if missing:
        print(f"{SCRIPT}: missing environment: {', '.join(missing)}", file=sys.stderr)
        return 2
    moment = now()
    target = out_root / moment.astimezone(timezone.utc).strftime("%Y-%m-%d")
    if target.exists():
        print(f"{SCRIPT}: refused: {target} already exists", file=sys.stderr)
        return 2
    try:
        target.mkdir(parents=True)
        (target / "pdfs").mkdir()
        dump(env["DATABASE_URL"], target / DUMP_FILE)
        bucket = store or default_store(env)
        objects = bucket.list("documents")
        if not objects:
            raise StepError("no objects under documents/ in the bucket")
        for obj in objects:
            dest = target / "pdfs" / Path(obj.name).relative_to("documents")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(bucket.download(obj.name))
        shutil.copyfile(manifest, target / "manifest.csv")
        provenance = {
            "created_utc": _iso_z(moment),
            "git_head": git_head(),
            "manifest_sha256": sha256_file(target / "manifest.csv"),
            "tables": list(TABLES),
            "pdf_count": len(objects),
        }
        (target / "snapshot.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8",
                                              newline="\n")
        _write_sums(target)
    except BaseException as exc:  # any failure or Ctrl-C leaves no partial snapshot behind
        shutil.rmtree(target, ignore_errors=True)
        if not isinstance(exc, Exception):
            raise
        print(f"{SCRIPT}: snapshot failed: {scrub(f'{type(exc).__name__}: {exc}')[:300]}", file=sys.stderr)
        return 1
    print(f"snapshot written: {target} ({len(objects)} pdfs)")
    return 0


def verify_snapshot(directory: Path) -> list[str]:
    """Problems found (empty = every file in SHA256SUMS matches)."""
    sums = directory / SUMS_FILE
    if not sums.is_file():
        return [f"{SUMS_FILE} missing"]
    try:
        text = sums.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [f"{SUMS_FILE} unreadable"]
    problems: list[str] = []
    entries = 0
    listed: set[str] = set()
    for raw in text.splitlines():
        if not raw.strip():
            continue
        digest, _, name = raw.partition("  ")
        digest = digest.lower()
        listed.add(name)
        entries += 1
        path = directory / name
        if not name or not _inside(path, directory):
            problems.append(f"{name or raw}: bad path")
        elif not path.is_file():
            problems.append(f"{name}: missing")
        elif sha256_file(path) != digest:
            problems.append(f"{name}: checksum mismatch")
    problems += [f"{required}: not listed in {SUMS_FILE}" for required in REQUIRED_ENTRIES if required not in listed]
    on_disk = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()} - {SUMS_FILE}
    problems += [f"{name}: not listed in {SUMS_FILE}" for name in sorted(on_disk - listed)]
    return problems if entries or problems else [f"{SUMS_FILE} is empty"]


def cmd_verify(directory: Path) -> int:
    problems = verify_snapshot(directory)
    for problem in problems:
        print(f"FAIL {problem}")
    if not problems:
        print(f"PASS verify {directory}")
    return 1 if problems else 0


# --------------------------------------------------------------------------- #
# drill
# --------------------------------------------------------------------------- #
def smoke_body(smoke_file: Path) -> dict:
    item = json.loads(smoke_file.read_text(encoding="utf-8"))[0]
    return {"question": item["question"], "corpus_version": "test",
            "question_date": item.get("question_date") or "2025-06-01"}


@dataclass
class Ops:
    row_counts: Callable[[], dict[str, int]] = local_row_counts
    restore: Callable[[Path], None] = docker_restore
    script: Callable[[Sequence[str], Mapping[str, str]], tuple[int, str]] = run_script
    smoke: Callable[[Mapping[str, str], str, dict], str] = default_smoke


def _drill_report(path: Path, moment: datetime, directory: Path, steps: list[tuple[str, bool, str]]) -> None:
    ok = all(passed for _, passed, _ in steps)
    out = ["# Demo restore drill", "", f"- UTC: {_iso_z(moment)}", f"- git HEAD: {_git_head()}",
           f"- snapshot: {directory.name}", f"- result: {'PASS' if ok else 'FAIL'}", "", "## Steps", ""]
    out += [f"- {'PASS' if passed else 'FAIL'} {name}" + (f": {detail}" if detail else "")
            for name, passed, detail in steps]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def drill(
    directory: Path,
    env: Mapping[str, str],
    *,
    api_url: str,
    report: Path,
    ops: Ops | None = None,
    smoke_file: Path = ROOT / "work" / "questions" / "eval_v2" / "smoke.json",
    now: Callable[[], datetime] = _utcnow,
) -> int:
    ops = ops or Ops()
    if not is_local_dsn(env.get("DATABASE_URL", "")):
        print(f"{SCRIPT}: refused: DATABASE_URL is not on localhost (run via scripts/local_eval.sh)",
              file=sys.stderr)
        return 2
    steps: list[tuple[str, bool, str]] = []

    def step(name: str, action: Callable[[], str]) -> bool:
        try:
            detail = action()
            steps.append((name, True, detail))
        except Exception as exc:
            steps.append((name, False, scrub(f"{type(exc).__name__}: {exc}")[:300]))
        print(f"{'PASS' if steps[-1][1] else 'FAIL'} {name}")
        return steps[-1][1]

    def do_verify() -> str:
        problems = verify_snapshot(directory)
        if problems:
            raise StepError("; ".join(problems[:5]))
        return ""

    def do_restore() -> str:
        held = {name: n for name, n in ops.row_counts().items() if n}
        if held:
            raise StepError("local corpus tables already hold rows; run 'supabase db reset' + migrate first")
        ops.restore(directory / DUMP_FILE)
        return ", ".join(f"{k}={v}" for k, v in ops.row_counts().items())

    def script_step(args: list[str]) -> Callable[[], str]:
        def action() -> str:
            code, note = ops.script(args, env)
            if code != 0:
                raise StepError(f"exit {code}" + (f" ({note})" if note else ""))
            return "exit 0"

        return action

    def do_smoke() -> str:
        last = ops.smoke(env, api_url, smoke_body(smoke_file))
        if last != "final":
            raise StepError(f"stream ended with {last!r}, expected 'final'")
        return "terminal event: final"

    sequence = (
        ("verify snapshot", do_verify),
        ("restore into local stack", do_restore),
        ("rebuild_index --version test", script_step(["scripts/rebuild_index.py", "--version", "test"])),
        ("sync_check --version test", script_step(["scripts/sync_check.py", "--version", "test"])),
        ("smoke question", do_smoke),
    )
    for name, action in sequence:
        if not step(name, action):
            break
    _drill_report(report, now(), directory, steps)
    print(f"report: {report}")
    return 0 if len(steps) == len(sequence) and all(p for _, p, _ in steps) else 1


# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None, environ: Mapping[str, str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    snap = sub.add_parser("snapshot")
    snap.add_argument("--out", type=Path, required=True)
    ver = sub.add_parser("verify")
    ver.add_argument("directory", type=Path)
    dr = sub.add_parser("drill")
    dr.add_argument("directory", type=Path)
    dr.add_argument("--api-url", default=None, help="default: API_URL or http://localhost:8080")
    dr.add_argument("--report", type=Path, default=None, help="default: reports/demo-drill-<UTC date>.md")
    args = parser.parse_args(argv)
    env = os.environ if environ is None else environ

    if args.command == "snapshot":
        return take_snapshot(args.out, env)
    if args.command == "verify":
        return cmd_verify(args.directory)
    moment = _utcnow()
    report = args.report or ROOT / "reports" / f"demo-drill-{moment:%Y-%m-%d}.md"
    api_url = (args.api_url or env.get("API_URL") or "http://localhost:8080").rstrip("/")
    if not (args.directory / SUMS_FILE).is_file():
        print(f"{SCRIPT}: {args.directory} is not a snapshot directory", file=sys.stderr)
        return 2
    return drill(args.directory, env, api_url=api_url, report=report)


if __name__ == "__main__":
    sys.exit(main())
