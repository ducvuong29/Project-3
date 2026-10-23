"""Contract gate matrix (breaking / version bump / base handling) with a fake oasdiff.

Stdlib-only; loads ``scripts/check_contract.py`` by path so the check does not
depend on the working directory or on package installation.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_contract.py"

_spec = importlib.util.spec_from_file_location("check_contract", SCRIPT)
assert _spec is not None and _spec.loader is not None
check_contract = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = check_contract
_spec.loader.exec_module(check_contract)

BASE_SPEC = {
    "openapi": "3.1.0",
    "info": {"title": "t", "version": "1"},
    "components": {
        "schemas": {
            "AskEvent": {
                "oneOf": [
                    {"$ref": "#/components/schemas/AskEventStatus"},
                    {"$ref": "#/components/schemas/AskEventGap"},
                ],
                "discriminator": {
                    "propertyName": "type",
                    "mapping": {
                        "status": "#/components/schemas/AskEventStatus",
                        "gap": "#/components/schemas/AskEventGap",
                    },
                },
            },
            "AskEventStatus": {
                "type": "object",
                "required": ["seq", "step"],
                "properties": {
                    "seq": {"type": "integer"},
                    "step": {"type": "string", "enum": ["split", "retrieve"]},
                },
            },
            "AskEventGap": {"type": "object", "properties": {"text": {"type": "string"}}},
        }
    },
}


def with_version(spec: dict, version: str) -> dict:
    spec = copy.deepcopy(spec)
    spec["info"]["version"] = version
    return spec


def removed_field() -> dict:
    spec = copy.deepcopy(BASE_SPEC)
    del spec["components"]["schemas"]["AskEventStatus"]["properties"]["seq"]
    return spec


class FakeRun:
    """Stands in for ``subprocess.run`` for both git and oasdiff."""

    def __init__(self, base: str | None, *, ref_ok: bool = True, oasdiff=None, oasdiff_rc=0):
        self.base, self.ref_ok = base, ref_ok
        self.oasdiff = oasdiff if oasdiff is not None else []
        self.oasdiff_rc = oasdiff_rc
        self.calls: list[list[str]] = []

    def __call__(self, args, **kwargs):
        self.calls.append(list(args))
        if args[0] == "git":
            sub = args[3]
            if sub == "rev-parse":
                return subprocess.CompletedProcess(args, 0 if self.ref_ok else 1, "", "")
            if sub == "cat-file":
                return subprocess.CompletedProcess(args, 0 if self.base is not None else 128, "", "")
            return subprocess.CompletedProcess(args, 0, self.base, "")
        return subprocess.CompletedProcess(
            args, self.oasdiff_rc, json.dumps(self.oasdiff), "boom" if self.oasdiff_rc else ""
        )


def write_head(tmp_path: Path, spec: dict | str | None) -> None:
    if spec is None:
        return
    target = tmp_path / "api" / "openapi.json"
    target.parent.mkdir(parents=True)
    target.write_text(spec if isinstance(spec, str) else json.dumps(spec), encoding="utf-8")


def run_check(tmp_path, head, base, **fake_kwargs) -> tuple[int, FakeRun]:
    write_head(tmp_path, head)
    fake = FakeRun(None if base is None else (base if isinstance(base, str) else json.dumps(base)), **fake_kwargs)
    return check_contract.main(["--base", "BASE", "--oasdiff", "oasdiff"], root=tmp_path, run=fake), fake


def test_breaking_without_bump_fails_and_lists_changes(tmp_path, capsys):
    oasdiff = [{"level": 3, "text": "removed the required property seq"}]
    code, _ = run_check(tmp_path, removed_field(), BASE_SPEC, oasdiff=oasdiff)
    err = capsys.readouterr().err
    assert code == 1
    assert "removed the required property seq" in err and "property removed" in err


def test_breaking_with_bump_passes(tmp_path):
    oasdiff = [{"level": 3, "text": "removed the required property seq"}]
    code, _ = run_check(tmp_path, with_version(removed_field(), "2"), BASE_SPEC, oasdiff=oasdiff)
    assert code == 0


def test_bump_without_breaking_passes(tmp_path):
    code, _ = run_check(tmp_path, with_version(BASE_SPEC, "2"), BASE_SPEC)
    assert code == 0


def test_no_change_passes(tmp_path):
    code, _ = run_check(tmp_path, BASE_SPEC, BASE_SPEC)
    assert code == 0


def test_warning_level_counts_as_breaking(tmp_path):
    code, _ = run_check(tmp_path, BASE_SPEC, BASE_SPEC, oasdiff=[{"level": 2, "text": "warn"}])
    assert code == 1


def test_info_level_is_not_breaking(tmp_path):
    code, _ = run_check(tmp_path, BASE_SPEC, BASE_SPEC, oasdiff=[{"level": 1, "text": "info"}])
    assert code == 0


@pytest.mark.parametrize(
    "mutate, expected",
    [
        (lambda s: s["components"]["schemas"]["AskEventStatus"]["properties"]["step"]["enum"].remove("retrieve"), "enum value"),
        (lambda s: s["components"]["schemas"]["AskEventStatus"]["required"].append("extra"), "newly required"),
        (lambda s: s["components"]["schemas"].pop("AskEventGap"), "schema AskEventGap removed"),
        (lambda s: s["components"]["schemas"]["AskEvent"]["oneOf"].pop(), "union member removed"),
        (lambda s: s["components"]["schemas"]["AskEvent"]["discriminator"]["mapping"].pop("gap"), "discriminator value removed"),
        (lambda s: s["components"]["schemas"]["AskEventStatus"]["properties"]["seq"].update(type="string"), "type changed"),
        (lambda s: s["components"]["schemas"]["AskEventStatus"]["properties"]["step"].update(anyOf=[{"type": "string"}]), "anyOf changed"),
        (lambda s: s["components"]["schemas"]["AskEventStatus"]["properties"]["tags"]["items"].update({"$ref": "#/x/Other"}), "items changed"),
        (lambda s: s["components"]["schemas"]["AskEventStatus"]["properties"]["usage"]["additionalProperties"].update(type="string"), "additionalProperties changed"),
        (lambda s: s["components"]["schemas"]["AskEventStatus"]["properties"]["kind"].update(const="b"), "const changed"),
        (lambda s: s["components"]["schemas"]["AskEventStatus"]["required"].remove("seq"), "no longer required"),
    ],
)
def test_structural_fallback_catches_what_oasdiff_misses(tmp_path, capsys, mutate, expected):
    base = copy.deepcopy(BASE_SPEC)
    props = base["components"]["schemas"]["AskEventStatus"]["properties"]
    props["tags"] = {"type": "array", "items": {"$ref": "#/x/Tag"}}
    props["usage"] = {"type": "object", "additionalProperties": {"type": "integer"}}
    props["kind"] = {"const": "a"}
    head = copy.deepcopy(base)
    mutate(head)
    code, _ = run_check(tmp_path, head, base, oasdiff=[])
    assert code == 1
    assert expected in capsys.readouterr().err


def test_added_optional_field_is_not_breaking(tmp_path):
    head = copy.deepcopy(BASE_SPEC)
    head["components"]["schemas"]["AskEventStatus"]["properties"]["note"] = {"type": "string"}
    code, _ = run_check(tmp_path, head, BASE_SPEC)
    assert code == 0


def test_head_version_lower_than_base_fails(tmp_path, capsys):
    code, _ = run_check(tmp_path, BASE_SPEC, with_version(BASE_SPEC, "2"))
    assert code == 1
    assert "backwards" in capsys.readouterr().err


def test_non_integer_head_version_fails(tmp_path, capsys):
    code, _ = run_check(tmp_path, with_version(BASE_SPEC, "x"), BASE_SPEC)
    assert code == 1
    assert "integer" in capsys.readouterr().err


def test_numeric_not_lexicographic_comparison(tmp_path):
    code, _ = run_check(tmp_path, with_version(BASE_SPEC, "10"), with_version(BASE_SPEC, "9"))
    assert code == 0


def test_corrupt_base_json_fails(tmp_path, capsys):
    code, _ = run_check(tmp_path, BASE_SPEC, "{not json")
    assert code == 1
    assert "base" in capsys.readouterr().err


def test_head_file_deleted_fails(tmp_path, capsys):
    code, _ = run_check(tmp_path, None, BASE_SPEC)
    assert code == 1
    assert "missing" in capsys.readouterr().err


def test_base_without_the_file_is_a_printed_skip(tmp_path, capsys):
    code, fake = run_check(tmp_path, BASE_SPEC, None)
    assert code == 0
    assert "SKIP" in capsys.readouterr().out
    assert not [call for call in fake.calls if call[0] != "git"]


def test_unreachable_base_fails_with_message(tmp_path, capsys):
    code, _ = run_check(tmp_path, BASE_SPEC, BASE_SPEC, ref_ok=False)
    assert code == 1
    assert "not reachable" in capsys.readouterr().err


def test_oasdiff_crash_exits_two(tmp_path, capsys):
    code, _ = run_check(tmp_path, BASE_SPEC, BASE_SPEC, oasdiff_rc=2)
    assert code == 2
    assert "oasdiff failed" in capsys.readouterr().err


def test_missing_oasdiff_binary_exits_two(tmp_path, capsys):
    write_head(tmp_path, BASE_SPEC)

    def run(args, **kwargs):
        if args[0] == "git":
            return FakeRun(json.dumps(BASE_SPEC))(args, **kwargs)
        raise FileNotFoundError(args[0])

    assert check_contract.main(["--base", "B", "--oasdiff", "nope"], root=tmp_path, run=run) == 2
    assert "cannot run oasdiff" in capsys.readouterr().err


def test_default_root_is_the_repository():
    assert check_contract.ROOT == ROOT
