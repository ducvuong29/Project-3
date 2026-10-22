#!/usr/bin/env python3
"""Verify questions/eval_v2/FREEZE.sha256 against the git blob at HEAD.

Each entry is ``<sha256>  <path>`` with paths relative to ``work/``. Hashes are
over canonical LF content, so the gate is identical on Windows and Linux and
matches what the repository stores. Fails on an empty or truncated manifest,
a malformed entry, a missing path, or any content mismatch.

    python scripts/eval_v2/verify_freeze.py
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
FREEZE = Path("questions/eval_v2/FREEZE.sha256")


def canonical_lf(content: bytes) -> bytes:
    return content.replace(b"\r\n", b"\n")


def head_hash(repo_root: Path, path: str) -> str | None:
    """Hash of ``work/<path>`` at HEAD, or None when the path is not committed."""
    result = subprocess.run(
        ["git", "show", f"HEAD:work/{path}"],
        cwd=repo_root,
        capture_output=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    if result.returncode != 0:
        return None
    return hashlib.sha256(canonical_lf(result.stdout)).hexdigest()


def main(root: Path | None = None) -> int:
    repo_root = (root or BASE.parent).resolve()
    freeze_path = repo_root / "work" / FREEZE
    if not freeze_path.is_file():
        print(f"FAIL {FREEZE.as_posix()}: not found")
        return 1
    text = freeze_path.read_text(encoding="utf-8")
    if not text.strip():
        print(f"FAIL {FREEZE.as_posix()}: empty")
        return 1
    if not text.endswith("\n"):
        print(f"FAIL {FREEZE.as_posix()}: last line has no trailing newline (truncated)")
        return 1

    status = 0
    for line in text.splitlines():
        parts = line.split("  ", 1)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            print(f"FAIL {FREEZE.as_posix()}: malformed line: {line!r}")
            status = 1
            continue
        expected, path = parts
        actual = head_hash(repo_root, path)
        if actual is None:
            print(f"FAIL {path}: not present in HEAD")
            status = 1
        elif actual != expected:
            print(f"FAIL {path}: frozen {expected}, HEAD content {actual}")
            status = 1
        else:
            print(f"OK {path}")
    return status


if __name__ == "__main__":
    sys.exit(main())
