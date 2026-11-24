"""Run gates: freeze (D1), source consistency, item validity, corpus, rung and scope."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from runner import errors
from runner.errors import GateError

REPO_ROOT = Path(__file__).resolve().parents[2]
WORK_TOOLS = REPO_ROOT / "work" / "tools"
VERIFY_FREEZE = REPO_ROOT / "work" / "scripts" / "eval_v2" / "verify_freeze.py"
VERIFY_SPLIT = REPO_ROOT / "work" / "scripts" / "eval_v2" / "verify_split.py"
QUESTIONS_REL = "questions/eval_v2"
FREEZE_REL = f"{QUESTIONS_REL}/FREEZE.sha256"
SOURCE_FILES = tuple(
    f"{QUESTIONS_REL}/{name}"
    for name in ("master.json", "dev.json", "test.json", "smoke.json", "split_manifest.json", "FREEZE.sha256")
)
FREEZE_TAG_GLOB = "freeze-test-*"
CIVIL_FAMILY = "civil_family"


@dataclass(frozen=True)
class FreezeInfo:
    tag: str | None
    manifest_sha256: str | None


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@lru_cache(maxsize=1)
def verify_freeze():
    """The single freeze verifier, loaded from ``work/scripts/eval_v2`` (never copied)."""
    return _load("runner_verify_freeze", VERIFY_FREEZE)


@lru_cache(maxsize=None)
def _work_tool(name: str):
    # ``schema`` and ``verify_dates`` import their sibling ``textutil`` by bare name.
    added = str(WORK_TOOLS) not in sys.path
    if added:
        sys.path.append(str(WORK_TOOLS))
    try:
        return _load(f"work_{name}", WORK_TOOLS / f"{name}.py")
    finally:
        if added:
            sys.path.remove(str(WORK_TOOLS))


def git(repo_root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=repo_root, capture_output=True, text=True,
        encoding="utf-8", check=False, stdin=subprocess.DEVNULL,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {result.stderr.strip()}")
    return result.stdout


def head_commit(repo_root: Path) -> str:
    return git(repo_root, "rev-parse", "HEAD").strip()


def _ensure_clean(repo_root: Path, paths: list[str]) -> None:
    dirty = git(repo_root, "status", "--porcelain", "--", *paths).strip()
    if dirty:
        raise GateError(
            errors.FREEZE_MANIFEST_MISMATCH,
            "uncommitted changes in frozen paths: " + "; ".join(dirty.splitlines()[:5]),
        )


def _manifest_paths(repo_root: Path) -> list[str]:
    text = (repo_root / "work" / FREEZE_REL).read_text(encoding="utf-8")
    return [f"work/{line.split('  ', 1)[1]}" for line in text.splitlines() if "  " in line]


def frozen_files_sha256(repo_root: Path) -> dict[str, str]:
    """``{path: canonical-LF git-blob sha256}`` of the six frozen question files at HEAD."""
    vf = verify_freeze()
    hashes = {}
    for path in sorted(SOURCE_FILES):
        digest = vf.head_hash(repo_root, path)
        if digest is None:
            raise GateError(errors.FREEZE_MANIFEST_MISMATCH, f"{path} is not present in HEAD")
        hashes[path] = digest
    return hashes


def question_set_sha256(repo_root: Path) -> str:
    lines = [f"{path}  {digest}\n" for path, digest in frozen_files_sha256(repo_root).items()]
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def freeze_gate(repo_root: Path) -> FreezeInfo:
    """Tier ``test``: a ``freeze-test-*`` tag on HEAD's lineage and every hash matching."""
    tags = sorted(git(repo_root, "tag", "--merged", "HEAD", "--list", FREEZE_TAG_GLOB).split())
    if not tags:
        raise GateError(errors.FREEZE_GATE_MISSING, f"no {FREEZE_TAG_GLOB} tag on HEAD's lineage")
    vf = verify_freeze()
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        status = vf.main(repo_root)
    if status != 0:
        failures = [ln for ln in buffer.getvalue().splitlines() if ln.startswith("FAIL")]
        raise GateError(errors.FREEZE_MANIFEST_MISMATCH, "; ".join(failures[:5]) or "verify_freeze failed")
    # verify_freeze hashes HEAD blobs; a hashed file edited but not committed must fail too.
    _ensure_clean(repo_root, _manifest_paths(repo_root))
    manifest = vf.head_hash(repo_root, FREEZE_REL)
    return FreezeInfo(tag=tags[-1], manifest_sha256=manifest)


def source_gate(repo_root: Path, tier: str) -> tuple[FreezeInfo, str]:
    """Freeze gate (test tier) plus the clean-tree check; returns the question-set hash."""
    info = FreezeInfo(None, None)
    if tier == "test":
        info = freeze_gate(repo_root)
    _ensure_clean(repo_root, [f"work/{QUESTIONS_REL}"])
    return info, question_set_sha256(repo_root)


def validate_items(items: list[dict], *, manifest: dict | None = None) -> None:
    """``schema.py`` (draft status, formats), a present ``question_date``, and ``verify_dates``."""
    schema = _work_tool("schema")
    problems = list(schema.validate_dataset(items, require_split=True, check_refs=False))
    for item in items:
        if not str(item.get("question_date") or "").strip():
            problems.append(f"[{item.get('id')}] question_date is missing")
    if manifest is not None:
        dates = _work_tool("verify_dates")
        for item in items:
            problems += [f"[{item.get('id')}] {code}: {msg}" for code, msg in dates.check_item(item, manifest)]
    if problems:
        raise GateError(errors.INVALID_ITEM, " | ".join(problems[:5]))


def load_manifest(path: Path) -> dict:
    return _work_tool("verify_dates").load_manifest(path)


def check_rung(rung: str, *, retrieval_only: bool) -> None:
    from rag.contracts import Rung

    if rung == "B1":
        raise GateError(errors.RUNG_NOT_SUPPORTED, "rung B1 is a manual case study (Story 4.2)")
    if rung not in {r.value for r in Rung}:
        raise GateError(errors.RUNG_NOT_SUPPORTED, f"unknown rung {rung!r}")
    if rung == "B0" and retrieval_only:
        raise GateError(errors.RUNG_NOT_SUPPORTED, "rung B0 retrieves nothing; refused for retrieval-only runs")


def check_scope(scope: str, *, retrieval_only: bool, sm2_override: bool) -> str:
    """The scope to record: retrieval-only runs are ``all``; an LLM run needs civil_family."""
    if retrieval_only:
        return "all"
    if scope != CIVIL_FAMILY and not sm2_override:
        raise GateError(
            errors.LLM_SCOPE_REQUIRES_CIVIL_FAMILY,
            "LLM runs cover only the Civil-Family slice; scope=all needs the explicit SM-2 override",
        )
    return scope


def check_corpus_flag(name: str | None) -> str:
    from rag.freeze import RESERVED_NAMES

    if not name:
        raise GateError(errors.CORPUS_VERSION_REQUIRED, "pass --corpus-version <frozen name>")
    if name in RESERVED_NAMES:
        raise GateError(errors.EVAL_REQUIRES_FROZEN_CORPUS, f"{name!r} is a reserved, unfrozen slot")
    return name


def split_gate(repo_root: Path) -> None:
    """Tier ``test``: ``verify_split.py`` (leakage checks) must exit 0; it is run, never copied."""
    result = subprocess.run(
        [sys.executable, str(VERIFY_SPLIT)], cwd=repo_root / "work", capture_output=True, text=True,
        encoding="utf-8", check=False, stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONUTF8": "1"},
    )
    if result.returncode != 0:
        failures = [ln for ln in result.stdout.splitlines() if ln.startswith("FAIL")]
        raise GateError(errors.SPLIT_CHECK_FAILED, "; ".join(failures[:5]) or "verify_split.py exited non-zero")


def corpus_gate(name: str, rows: list[dict[str, Any]], members: int, expected: int) -> str:
    """Tier ``test``: frozen version whose member count equals the manifest's row count (49)."""
    try:
        fingerprint = corpus_fingerprint(name, rows)
    except GateError as exc:
        raise GateError(errors.CORPUS_NOT_FROZEN, exc.message) from exc
    if members != expected:
        raise GateError(
            errors.CORPUS_NOT_FROZEN, f"corpus version {name!r} has {members} member(s); the manifest lists {expected}"
        )
    return fingerprint


def once_only_gate(
    rung: str, corpus_version: str, existing: list[dict[str, Any]], runs_dir: Path, *, resuming: bool = False
) -> None:
    """Refuse a second Test run: a completed DB row or run file means ``test_already_run``, an
    unfinished row ``test_run_incomplete`` (resume it instead). With ``resuming`` only a completed
    one refuses."""
    if any(r["status"] == "completed" for r in existing) or _completed_test_file(runs_dir, rung, corpus_version):
        raise GateError(errors.TEST_ALREADY_RUN, f"a completed Test run for {rung} on {corpus_version!r} exists")
    if existing and not resuming:
        ids = ", ".join(r["run_id"] for r in existing)
        raise GateError(errors.TEST_RUN_INCOMPLETE, f"{rung} has an unfinished Test run ({ids}); use --resume")


def _completed_test_file(runs_dir: Path, rung: str, corpus_version: str) -> bool:
    for path in sorted(runs_dir.glob(f"test-{rung}-*.json")):
        try:
            run = json.loads(path.read_text(encoding="utf-8")).get("run", {})
        except (OSError, ValueError):
            continue
        if run.get("status") == "completed" and run.get("rung") == rung and run.get("corpus_version") == corpus_version:
            return True
    return False


def corpus_fingerprint(name: str, rows: list[dict[str, Any]]) -> str:
    """One distinct fingerprint across the version's frozen layout rows, else refuse."""
    fingerprints = {r.get("fingerprint") for r in rows}
    if not rows or any(r.get("frozen_at") is None for r in rows) or len(fingerprints) != 1 or None in fingerprints:
        raise GateError(errors.EVAL_REQUIRES_FROZEN_CORPUS, f"corpus version {name!r} is not frozen")
    return next(iter(fingerprints))
