"""Shared fixtures for the Story 4.1 runner tests: fake store, fake server, tmp git repo."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

EVAL = Path(__file__).resolve().parents[1]
REPO = EVAL.parent
FIXTURES = EVAL / "tests" / "fixtures"
REAL_QUESTIONS = REPO / "work" / "questions" / "eval_v2"
MANIFEST = REPO / "work" / "corpus" / "manifest.csv"
with MANIFEST.open(newline="", encoding="utf-8-sig") as _f:
    MANIFEST_ROWS = sum(1 for _row in csv.DictReader(_f) if (_row.get("law_id") or "").strip())
FREEZE_TAG = "freeze-test-2026-11-16"
ENVIRON = {"EVAL_JWT": "jwt-for-tests", "EVAL_KEY": "key-for-tests", "DATABASE_URL": "postgresql://unused"}


class MemoryStore:
    """In-memory twin of ``runner.store.PgStore`` (same interface, same uniqueness rule)."""

    def __init__(self, corpus: dict[str, list[dict]] | None = None) -> None:
        self.corpus = corpus if corpus is not None else {
            "corpus-v1": [{"fingerprint": "fp-1", "frozen_at": datetime(2026, 11, 1, tzinfo=timezone.utc)}]
        }
        self.members: dict[str, int] = {"corpus-v1": MANIFEST_ROWS}
        self.runs: dict[str, dict] = {}
        self.rows: dict[str, list[dict]] = {}

    def member_count(self, name):
        return self.members.get(name, 0)

    def test_runs(self, rung, corpus_version):
        keys = ("run_id", "status", "git_commit", "question_set_sha256", "corpus_fingerprint")
        return [{k: r[k] for k in keys} for r in self.runs.values()
                if r["tier"] == "test" and r["rung"] == rung and r["corpus_version"] == corpus_version]

    def reopen_run(self, run_id):
        self.runs[run_id]["status"] = "running"

    def corpus_rows(self, name):
        return self.corpus.get(name, [])

    def insert_run(self, run):
        row = {"freeze_tag": None, "freeze_manifest_sha256": None, "sm2_override": False,
               "cost_usd": Decimal("0"), "cache_hits": {},
               "run_date": datetime(2026, 11, 16, 1, 2, 3, 456789, tzinfo=timezone.utc), **run}
        if row["tier"] == "test":  # the partial unique index of migration 0015
            assert not self.test_runs(row["rung"], row["corpus_version"]), "unique violated"
        self.runs[row["run_id"]] = row
        self.rows[row["run_id"]] = []

    def set_config_hash(self, run_id, config_hash):
        self.runs[run_id]["config_hash"] = config_hash

    def insert_result(self, run_id, row):
        assert all(r["question_id"] != row["question_id"] for r in self.rows[run_id]), "unique violated"
        self.rows[run_id].append(dict(row))

    def finish_run(self, run_id, status, cost_usd, cache_hits):
        self.runs[run_id].update(status=status, cost_usd=cost_usd, cache_hits=cache_hits)

    def get_run(self, run_id):
        return self.runs.get(run_id)

    def results(self, run_id):
        return sorted(self.rows.get(run_id, []), key=lambda r: r["question_id"])


class FakeServer:
    """``httpx.MockTransport`` handler replaying the recorded SSE fixtures; records bodies."""

    def __init__(self, *, fail_on_call: int | None = None, status: int = 200, odd_frame_on_call: int | None = None,
                 fail_from_call: int | None = None) -> None:
        self.bodies: list[bytes] = []
        self.headers: list[httpx.Headers] = []
        self.fail_on_call = fail_on_call
        self.fail_from_call = fail_from_call  # every call from this number on fails
        self.status = status
        self.odd_frame_on_call = odd_frame_on_call

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.bodies.append(request.content)
        self.headers.append(request.headers)
        call = len(self.bodies)
        if call == self.fail_on_call or (self.fail_from_call is not None and call >= self.fail_from_call):
            return httpx.Response(self.status, json={"code": "boom"})
        body = json.loads(request.content)
        name = "stop_after_retrieve" if body.get("stop_after") else "full_answer"
        data = (FIXTURES / f"{name}.sse").read_bytes()
        if call == self.odd_frame_on_call:
            odd = b'event: weird\ndata: {"type": "weird", "seq": 3}\n\n'
            first, rest = data.split(b"\n\n", 1)
            data = first + b"\n\n" + odd + rest
        return httpx.Response(200, content=data, headers={"content-type": "text/event-stream"})

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self), base_url="http://ask.test")


@pytest.fixture(autouse=True)
def _no_backoff_sleep_and_split_check(monkeypatch):
    """No real sleeping, and ``verify_split.py`` (which reads the real repo) stays out of tmp-repo tests."""
    from runner import gate, runner

    monkeypatch.setattr(runner, "_sleep", lambda seconds: None)
    monkeypatch.setattr(gate, "split_gate", lambda repo_root: None)


@pytest.fixture()
def server() -> FakeServer:
    return FakeServer()


@pytest.fixture()
def store() -> MemoryStore:
    return MemoryStore()


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *args],
        cwd=root, check=True, capture_output=True, stdin=subprocess.DEVNULL,
    )


def _dump(rows: list[dict]) -> bytes:
    return (json.dumps(rows, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def _subset(rows: list[dict]) -> list[dict]:
    """Schema-valid real items: 3 Civil-Family, 1 outside unanswerable, 1 outside answerable."""
    cf = {"dan_su", "hon_nhan_gia_dinh"}
    pick = [r for r in rows if r["domain"] in cf][:3]
    pick += [r for r in rows if r["domain"] not in cf and r["question_type"] == "unanswerable"][:1]
    pick += [r for r in rows if r["domain"] not in cf and r["question_type"] != "unanswerable"][:1]
    return pick


def make_repo(root: Path, *, tag: bool = False, dev_edit=None, test_edit=None) -> Path:
    """A tiny git repo laid out like the real one, with a committed ``FREEZE.sha256``."""
    questions = root / "work" / "questions" / "eval_v2"
    questions.mkdir(parents=True)
    dev = _subset(json.loads((REAL_QUESTIONS / "dev.json").read_text(encoding="utf-8")))
    test = _subset(json.loads((REAL_QUESTIONS / "test.json").read_text(encoding="utf-8")))
    if dev_edit:
        dev_edit(dev)
    if test_edit:
        test_edit(test)
    files = {
        "questions/eval_v2/master.json": _dump(dev + test),
        "questions/eval_v2/dev.json": _dump(dev),
        "questions/eval_v2/test.json": _dump(test),
        "questions/eval_v2/smoke.json": _dump(dev[:2]),
        "questions/eval_v2/split_manifest.json": b'{"note": "tiny"}\n',
        "tools/schema.py": b"# hashed tool\n",
        "scripts/eval_v2/freeze.py": b"# hashed script\n",
    }
    freeze = ""
    for rel, content in files.items():
        target = root / "work" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        freeze += f"{hashlib.sha256(content).hexdigest()}  {rel}\n"
    (questions / "FREEZE.sha256").write_bytes(freeze.encode("utf-8"))
    _git(root, "init", "-q", "-b", "develop")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "freeze")
    if tag:
        _git(root, "tag", FREEZE_TAG)
    return root


def commit_all(root: Path, message: str = "change") -> None:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path / "repo")
