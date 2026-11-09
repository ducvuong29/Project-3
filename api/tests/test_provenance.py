"""Story 3.9a: the ``meta.git_commit`` fallback."""
from __future__ import annotations

import hashlib
import re

import pytest

from app.provenance import git_commit, source_digest


def _write(root, relative, content):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_git_commit_prefers_the_environment_value(tmp_path):
    _write(tmp_path, "api/a.py", b"print('a')\n")
    assert git_commit({"GIT_COMMIT": "abc123"}) == "abc123"


def test_missing_or_empty_git_commit_is_nogit_plus_the_api_digest(tmp_path, monkeypatch):
    monkeypatch.setattr("app.provenance._api_digest", lambda: source_digest(tmp_path))
    _write(tmp_path, "api/a.py", b"x = 1\n")
    digest = source_digest(tmp_path)
    assert git_commit({}) == "nogit:" + digest
    assert git_commit({"GIT_COMMIT": ""}) == "nogit:" + digest
    assert re.fullmatch(r"nogit:[0-9a-f]{64}", git_commit({}))


def test_the_digest_is_stable_across_calls(tmp_path):
    _write(tmp_path, "api/a.py", b"x = 1\n")
    _write(tmp_path, "api/pkg/b.py", b"y = 2\n")
    assert source_digest(tmp_path) == source_digest(tmp_path)


def test_each_file_contributes_its_relative_path_and_bytes(tmp_path):
    one = tmp_path / "one"
    two = tmp_path / "two"
    _write(one, "api/a.py", b"x = 1\n")
    _write(two, "api/a.py", b"x = 2\n")
    assert source_digest(one) != source_digest(two)
    renamed = tmp_path / "renamed"
    _write(renamed, "api/b.py", b"x = 1\n")
    assert source_digest(one) != source_digest(renamed)


@pytest.mark.parametrize("cache", ["__pycache__", ".pytest_cache", ".ruff_cache"])
def test_local_tool_caches_are_excluded(tmp_path, cache):
    _write(tmp_path, "api/a.py", b"x = 1\n")
    before = source_digest(tmp_path)
    _write(tmp_path, f"api/{cache}/a.cache", b"\x00junk")
    assert source_digest(tmp_path) == before


def test_the_git_commit_matches_the_manual_sha256(tmp_path):
    """The framing is named in the spec: sorted (relative path, bytes) pairs."""
    _write(tmp_path, "api/a.py", b"x = 1\n")
    _write(tmp_path, "api/pkg/b.py", b"y = 2\n")
    expected = hashlib.sha256(
        b"api/a.py\0x = 1\n\0api/pkg/b.py\0y = 2\n\0"
    ).hexdigest()
    assert source_digest(tmp_path) == expected
