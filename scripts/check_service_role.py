#!/usr/bin/env python3
"""Fail when Supabase service-role material can reach the web bundle (stdlib only).

Rules (findings name the file or variable and the rule, never the value):
  jwt          a JWT-shaped string whose payload has ``role == "service_role"``
  sb_secret    ``sb_secret_`` followed by a key body
  identifier   the identifier ``SERVICE_ROLE_KEY`` (web source only)

``NEXT_PUBLIC_*`` values (os.environ plus an optional --env-file) get the first two rules.
Exit codes: 0 clean, 1 findings, 2 usage error or a path that does not exist.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
from collections.abc import Iterator
from pathlib import Path

JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{4,}\.(eyJ[A-Za-z0-9_-]{4,})\.[A-Za-z0-9_-]*")
SB_SECRET_RE = re.compile(r"sb_secret_[A-Za-z0-9_-]{8,}")
IDENTIFIER_RE = re.compile(r"SERVICE_ROLE_KEY")
SOURCE_SKIP_DIRS = frozenset({"node_modules", ".next", ".vercel", "test-results"})


class EmptyTreeError(Exception):
    """A scanned tree held no files: a vacuous pass is a failure."""


def _has_service_role_jwt(text: str) -> bool:
    for match in JWT_RE.finditer(text):
        segment = match.group(1)
        try:
            payload = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
        except ValueError:
            continue
        if isinstance(payload, dict) and payload.get("role") == "service_role":
            return True
    return False


def scan_text(text: str, *, source: bool) -> list[str]:
    rules = []
    if _has_service_role_jwt(text):
        rules.append("jwt")
    if SB_SECRET_RE.search(text):
        rules.append("sb_secret")
    if source and IDENTIFIER_RE.search(text):
        rules.append("identifier")
    return rules


def _files(root: Path, skip: frozenset[str], skip_next_cache: bool) -> Iterator[Path]:
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        dirnames[:] = [
            d for d in dirnames
            if d not in skip and not (skip_next_cache and d == "cache" and here.name == ".next")
        ]
        for name in filenames:
            yield here / name


def scan_tree(root: Path, *, source: bool) -> list[str]:
    skip = SOURCE_SKIP_DIRS if source else frozenset()
    findings = []
    files = list(_files(root, skip, skip_next_cache=not source))
    if not files:
        raise EmptyTreeError(str(root))
    for path in files:
        try:
            text = path.read_bytes().decode("utf-8", errors="replace")
        except OSError as exc:
            findings.append(f"{path}: unreadable ({exc.__class__.__name__})")
            continue
        for rule in scan_text(text, source=source):
            findings.append(f"{path}: {rule}")
    return findings


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        values[key.strip()] = value.strip().strip("\"'")
    return values


def scan_public_env(values: dict[str, str], origin: str) -> list[str]:
    findings = []
    for name, value in values.items():
        if name.startswith("NEXT_PUBLIC_"):
            for rule in scan_text(value, source=False):
                findings.append(f"{origin} {name}: {rule}")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--build", type=Path, help="built output directory to scan")
    parser.add_argument("--source", type=Path, help="web source directory to scan")
    parser.add_argument("--env-file", type=Path, help="env file whose NEXT_PUBLIC_* values are scanned")
    args = parser.parse_args(argv)

    if args.build is None and args.source is None and args.env_file is None:
        parser.error("give at least one of --build, --source, --env-file")
    missing = [str(p) for p in (args.build, args.source, args.env_file) if p is not None and not p.exists()]
    if missing:
        print("check_service_role: path not found: " + ", ".join(missing), file=sys.stderr)
        return 2

    findings = scan_public_env(dict(os.environ), "environment")
    try:
        if args.env_file:
            findings += scan_public_env(parse_env_file(args.env_file), str(args.env_file))
        if args.build:
            findings += scan_tree(args.build, source=False)
        if args.source:
            findings += scan_tree(args.source, source=True)
    except EmptyTreeError as exc:
        print(f"check_service_role: no files to scan under {exc}", file=sys.stderr)
        return 2

    if findings:
        print("check_service_role: service-role material found:", file=sys.stderr)
        for finding in findings:
            print(f"  {finding}", file=sys.stderr)
        return 1
    print("check_service_role: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
