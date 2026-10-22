"""verify_freeze.py: matching, mismatched, empty and truncated manifests."""

from __future__ import annotations

import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "eval_v2" / "verify_freeze.py"

_spec = importlib.util.spec_from_file_location("verify_freeze", SCRIPT)
assert _spec is not None and _spec.loader is not None
verify_freeze = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = verify_freeze
_spec.loader.exec_module(verify_freeze)


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, stdin=subprocess.DEVNULL
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "core.autocrlf", "false")
    manifest = repo / "work" / "corpus" / "manifest.csv"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("law_id,title\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def _frozen_hash(repo: Path, path: str) -> str:
    blob = subprocess.run(
        ["git", "show", f"HEAD:work/{path}"],
        cwd=repo,
        capture_output=True,
        check=True,
        stdin=subprocess.DEVNULL,
    ).stdout
    return hashlib.sha256(blob.replace(b"\r\n", b"\n")).hexdigest()


def _write_freeze(repo: Path, entries: list[tuple[str, str]], newline: bool = True) -> Path:
    freeze = repo / "work" / "questions" / "eval_v2" / "FREEZE.sha256"
    freeze.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(f"{digest}  {path}\n" for digest, path in entries)
    if not newline:
        body = body.rstrip("\n")
    freeze.write_text(body, encoding="utf-8", newline="\n")
    return freeze


def test_matching_entry_passes(tmp_path, capsys):
    repo = _repo(tmp_path)
    digest = _frozen_hash(repo, "corpus/manifest.csv")
    _write_freeze(repo, [(digest, "corpus/manifest.csv")])

    assert verify_freeze.main(repo) == 0
    assert capsys.readouterr().out.splitlines() == ["OK corpus/manifest.csv"]


def test_mismatch_fails_and_names_the_file(tmp_path, capsys):
    repo = _repo(tmp_path)
    _write_freeze(repo, [("0" * 64, "corpus/manifest.csv")])

    assert verify_freeze.main(repo) == 1
    assert "FAIL corpus/manifest.csv" in capsys.readouterr().out


def test_empty_manifest_fails(tmp_path, capsys):
    repo = _repo(tmp_path)
    _write_freeze(repo, [])

    assert verify_freeze.main(repo) == 1
    assert "empty" in capsys.readouterr().out


def test_truncated_manifest_fails(tmp_path, capsys):
    repo = _repo(tmp_path)
    digest = _frozen_hash(repo, "corpus/manifest.csv")
    _write_freeze(repo, [(digest, "corpus/manifest.csv")], newline=False)

    assert verify_freeze.main(repo) == 1
    assert "trailing newline" in capsys.readouterr().out
