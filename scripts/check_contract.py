#!/usr/bin/env python3
"""Gate a change to ``api/openapi.json`` (Story 1.3, AD-3): breaking needs a version bump.

    python scripts/check_contract.py --base <git ref> [--oasdiff PATH]

Compares the exported contract at ``--base`` with the working tree. Breaking
changes (oasdiff ERR+WARN, plus a structural ``components.schemas`` diff for what
oasdiff does not flag on the response side: removed enum values, added required
fields, removed schemas/union members) require ``info.version`` to grow; the
version is an integer. Exit 0 ok/skip, 1 contract violation, 2 tool error.
stdlib-only; the oasdiff binary and git run through an injectable ``run``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SPEC = "api/openapi.json"
OASDIFF_MIN_LEVEL = 2  # oasdiff levels: 1 info, 2 warning, 3 error; WARN counts as breaking

Runner = Callable[..., "subprocess.CompletedProcess[str]"]


class ToolError(Exception):
    """oasdiff or git failed; exit code 2."""


class ContractError(Exception):
    """The contract or its versions are invalid; exit code 1."""


def _git(run: Runner, root: Path, *args: str) -> "subprocess.CompletedProcess[str]":
    return run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")


def load_base(run: Runner, root: Path, ref: str) -> str | None:
    """Base spec text, or None when the base commit has no ``api/openapi.json``."""
    if _git(run, root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode != 0:
        raise ContractError(
            f"base ref {ref!r} is not reachable; fetch full history (fetch-depth: 0) "
            "or pass a reachable --base"
        )
    if _git(run, root, "cat-file", "-e", f"{ref}:{SPEC}").returncode != 0:
        return None
    shown = _git(run, root, "show", f"{ref}:{SPEC}")
    if shown.returncode != 0:
        raise ToolError(f"git show {ref}:{SPEC} failed: {shown.stderr.strip()}")
    return shown.stdout


def parse_spec(text: str, label: str) -> dict[str, Any]:
    try:
        spec = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ContractError(f"{label} {SPEC} is not valid JSON: {exc}") from exc
    if not isinstance(spec, dict):
        raise ContractError(f"{label} {SPEC} is not a JSON object")
    return spec


def schema_version(spec: dict[str, Any], label: str) -> int:
    info = spec.get("info")
    version = info.get("version") if isinstance(info, dict) else None
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+", version):
        raise ContractError(f"{label} info.version must be an integer string, got {version!r}")
    return int(version)


def oasdiff_breaking(run: Runner, binary: str, base: str, head: str) -> list[str]:
    try:
        result = run(
            [binary, "breaking", base, head, "--format", "json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except OSError as exc:
        raise ToolError(f"cannot run oasdiff ({binary}): {exc}") from exc
    if result.returncode != 0:
        raise ToolError(f"oasdiff failed (exit {result.returncode}): {result.stderr.strip()}")
    out = result.stdout.strip()
    try:
        changes = json.loads(out) if out else []
    except json.JSONDecodeError as exc:
        raise ToolError(f"oasdiff printed unparseable output: {exc}") from exc
    return [
        f"oasdiff: {change.get('text', change)}"
        for change in changes or []
        if change.get("level", OASDIFF_MIN_LEVEL) >= OASDIFF_MIN_LEVEL
    ]


PROPERTY_KEYS = ("type", "$ref", "format", "anyOf", "items", "additionalProperties", "const")


def _canon(value: Any) -> str:
    return json.dumps(value, sort_keys=True)


def _members(schema: dict[str, Any]) -> list[str]:
    return [m.get("$ref", json.dumps(m, sort_keys=True)) for m in schema.get("oneOf", [])]


def _removed_enum(old: dict[str, Any], new: dict[str, Any]) -> list[Any]:
    if "enum" not in old:
        return []
    return [value for value in old["enum"] if value not in new.get("enum", old["enum"])]


def _compare_schema(name: str, old: dict[str, Any], new: dict[str, Any], out: list[str]) -> None:
    removed = _removed_enum(old, new)
    if removed:
        out.append(f"structural: {name}: enum value(s) removed: {removed}")
    for member in _members(old):
        if member not in _members(new):
            out.append(f"structural: {name}: union member removed: {member}")
    new_mapping = new.get("discriminator", {}).get("mapping", {})
    for key in old.get("discriminator", {}).get("mapping", {}):
        if key not in new_mapping:
            out.append(f"structural: {name}: discriminator value removed: {key}")
    dropped_required = sorted(set(old.get("required", [])) - set(new.get("required", [])))
    if dropped_required:
        out.append(f"structural: {name}: field(s) no longer required: {dropped_required}")
    added_required = sorted(set(new.get("required", [])) - set(old.get("required", [])))
    if added_required:
        out.append(f"structural: {name}: newly required field(s): {added_required}")
    new_props = new.get("properties", {})
    for prop, old_prop in old.get("properties", {}).items():
        if prop not in new_props:
            out.append(f"structural: {name}.{prop}: property removed")
            continue
        new_prop = new_props[prop]
        for key in PROPERTY_KEYS:
            if _canon(old_prop.get(key)) != _canon(new_prop.get(key)):
                out.append(
                    f"structural: {name}.{prop}: {key} changed "
                    f"{old_prop.get(key)!r} -> {new_prop.get(key)!r}"
                )
        removed = _removed_enum(old_prop, new_prop)
        if removed:
            out.append(f"structural: {name}.{prop}: enum value(s) removed: {removed}")


def structural_breaking(base: dict[str, Any], head: dict[str, Any]) -> list[str]:
    """Breaking changes in ``components.schemas`` that oasdiff may not report."""
    old = base.get("components", {}).get("schemas", {})
    new = head.get("components", {}).get("schemas", {})
    out: list[str] = []
    for name, schema in old.items():
        if name not in new:
            out.append(f"structural: schema {name} removed")
        else:
            _compare_schema(name, schema, new[name], out)
    return out


def check(root: Path, ref: str, run: Runner, binary: str) -> int:
    head_path = root / SPEC
    base_text = load_base(run, root, ref)
    if base_text is None:
        print(f"SKIP — base {ref} has no {SPEC}; first contract change, nothing to compare")
        return 0
    if not head_path.is_file():
        raise ContractError(f"{SPEC} exists at base {ref} but is missing in the working tree")
    base = parse_spec(base_text, "base")
    head = parse_spec(head_path.read_text(encoding="utf-8"), "head")
    base_version = schema_version(base, "base")
    head_version = schema_version(head, "head")
    if head_version < base_version:
        raise ContractError(f"info.version went backwards: base {base_version}, head {head_version}")

    with tempfile.TemporaryDirectory() as tmp:
        base_file = Path(tmp) / "base.json"
        base_file.write_text(base_text, encoding="utf-8", newline="\n")
        changes = oasdiff_breaking(run, binary, str(base_file), str(head_path))
    changes += structural_breaking(base, head)

    if changes and head_version <= base_version:
        listing = "\n".join(f"  - {change}" for change in changes)
        raise ContractError(
            f"breaking contract change without a version bump (info.version stays {head_version}); "
            f"bump SCHEMA_VERSION in api/rag/contracts.py:\n{listing}"
        )
    if changes:
        print(f"OK — {len(changes)} breaking change(s), version bumped {base_version} -> {head_version}")
    else:
        print(f"OK — no breaking changes (version {base_version} -> {head_version})")
    return 0


def main(argv: list[str] | None = None, root: Path = ROOT, run: Runner = subprocess.run) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="git ref/sha of the contract to compare against")
    parser.add_argument("--oasdiff", default=os.environ.get("OASDIFF", "oasdiff"))
    args = parser.parse_args(argv)
    try:
        return check(root, args.base, run, args.oasdiff)
    except ContractError as exc:
        print(f"FAIL — {exc}", file=sys.stderr)
        return 1
    except ToolError as exc:
        print(f"ERROR — {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
