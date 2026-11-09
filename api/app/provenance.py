"""The ``meta.git_commit`` value: env ``GIT_COMMIT`` or a local source digest.

Without ``GIT_COMMIT`` (a dev checkout or a local run) the commit is
``"nogit:"`` plus a SHA-256 over the sorted ``(relative path, bytes)`` of every
file under ``api/``, excluding ``__pycache__`` and local tool caches
(``.pytest_cache``, ``.ruff_cache``). The digest is computed once per process;
the env value is read at each call so a test can inject one.
"""
from __future__ import annotations

import hashlib
import os
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path

_API_ROOT = Path(__file__).resolve().parents[1]
_EXCLUDED_PARTS = frozenset({"__pycache__", ".pytest_cache", ".ruff_cache"})


def source_digest(root: Path) -> str:
    """SHA-256 over the sorted (POSIX relative path, bytes) pairs under ``root``."""
    digest = hashlib.sha256()
    files = [
        path
        for path in root.rglob("*")
        if path.is_file()
        and not _EXCLUDED_PARTS.intersection(path.relative_to(root).parts)
    ]
    for path in sorted(files, key=lambda path: path.relative_to(root).as_posix()):
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


@lru_cache(maxsize=1)
def _api_digest() -> str:
    return source_digest(_API_ROOT)


def git_commit(environ: Mapping[str, str]) -> str:
    """``GIT_COMMIT`` when set, else ``"nogit:"`` plus the ``api/`` digest."""
    sent = environ.get("GIT_COMMIT")
    if sent:
        return sent
    return "nogit:" + _api_digest()
