"""Story 3.3c: ``scripts/drop_collection.py``.

The CLI is loaded by path and driven with a recording stub index, so the whole
guard/no-op/drop matrix runs without Qdrant. Only the ``fixed`` layout may ever
be dropped, and a non-fixed layout must be refused before the index is touched.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from rag.ports import SearchIndexUnavailable

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "drop_collection.py"

ENV = {
    "QDRANT_URL": "http://qdrant.invalid:6333",
    "QDRANT_API_KEY": "qdrant-key",
}


@pytest.fixture(scope="module")
def cli():
    name = "drop_collection_under_test"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class StubIndex:
    """Answers one existence question and records every drop."""

    def __init__(self, *, exists: bool = True, error: BaseException | None = None):
        self.exists = exists
        self.error = error
        self.exists_calls: list[str] = []
        self.dropped: list[str] = []

    def collection_exists(self, collection: str) -> bool:
        self.exists_calls.append(collection)
        if self.error is not None:
            raise self.error
        return self.exists

    def drop_collection(self, collection: str) -> None:
        self.dropped.append(collection)


def _run(cli, capsys, argv, *, index=None, env=ENV, make_index=None):
    calls: list[tuple[str, str | None]] = []

    def factory(url: str, api_key: str | None):
        calls.append((url, api_key))
        return index

    code = cli.main(
        list(argv),
        env,
        make_index=make_index or (factory if index is not None else None),
    )
    return code, capsys.readouterr(), calls


def _one_line(captured, code: str) -> None:
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 1, captured.err
    assert lines[0].startswith(f"drop_collection: {code}: "), captured.err


# --------------------------------------------------------------------------- #
# Guards
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("layout", ["article", "article_bc"])
def test_non_fixed_layout_exits_two_without_contacting_the_index(
    cli, capsys, layout: str
) -> None:
    def factory(url, api_key):
        pytest.fail("the index must not be contacted for a non-fixed layout")

    code, captured, _ = _run(
        cli,
        capsys,
        ["--version", "live", "--layout", layout],
        env=ENV,
        make_index=factory,
    )
    assert code == 2
    _one_line(captured, "invalid_input")
    assert "only the fixed layout may be dropped" in captured.err


def test_an_unknown_layout_is_an_argparse_error_before_the_index(cli, capsys) -> None:
    code, captured, _ = _run(
        cli,
        capsys,
        ["--version", "live", "--layout", "nope"],
        make_index=lambda url, key: pytest.fail("must not connect"),
    )
    assert code == 2
    _one_line(captured, "invalid_input")


def test_missing_qdrant_url_exits_two_before_the_index(cli, capsys) -> None:
    code, captured, calls = _run(
        cli,
        capsys,
        ["--version", "live"],
        index=StubIndex(),
        env={"QDRANT_API_KEY": "key"},
    )
    assert code == 2
    _one_line(captured, "invalid_input")
    assert "QDRANT_URL" in captured.err
    assert calls == []


def test_an_invalid_version_exits_two_before_the_index(cli, capsys) -> None:
    code, captured, calls = _run(
        cli,
        capsys,
        ["--version", "bad version"],
        index=StubIndex(),
    )
    assert code == 2
    _one_line(captured, "invalid_input")
    assert calls == []


# --------------------------------------------------------------------------- #
# No-op and drop
# --------------------------------------------------------------------------- #
def test_a_missing_collection_is_a_no_op(cli, capsys) -> None:
    index = StubIndex(exists=False)
    code, captured, calls = _run(cli, capsys, ["--version", "live"], index=index)
    assert code == 0
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "collection": "live__fixed__word",
        "dropped": False,
        "reason": "absent",
    }
    assert index.exists_calls == ["live__fixed__word"]
    assert index.dropped == []
    assert calls == [(ENV["QDRANT_URL"], ENV["QDRANT_API_KEY"])]


def test_the_default_layout_and_tokenizer_build_the_exact_name_and_drop_it(
    cli, capsys
) -> None:
    index = StubIndex(exists=True)
    code, captured, _ = _run(cli, capsys, ["--version", "live"], index=index)
    assert code == 0
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "collection": "live__fixed__word",
        "dropped": True,
    }
    assert index.exists_calls == ["live__fixed__word"]
    assert index.dropped == ["live__fixed__word"]


def test_an_explicit_syllable_tokenizer_is_honoured(cli, capsys) -> None:
    index = StubIndex(exists=True)
    code, captured, _ = _run(
        cli,
        capsys,
        ["--version", "v2026", "--layout", "fixed", "--tokenizer", "syllable"],
        index=index,
    )
    assert code == 0
    assert json.loads(captured.out) == {
        "collection": "v2026__fixed__syllable",
        "dropped": True,
    }
    assert index.dropped == ["v2026__fixed__syllable"]


def test_the_api_key_is_optional(cli, capsys) -> None:
    index = StubIndex(exists=False)
    code, captured, calls = _run(
        cli, capsys, ["--version", "live"], index=index, env={"QDRANT_URL": ENV["QDRANT_URL"]}
    )
    assert code == 0
    assert calls == [(ENV["QDRANT_URL"], None)]
    assert json.loads(captured.out)["dropped"] is False


# --------------------------------------------------------------------------- #
# Failures
# --------------------------------------------------------------------------- #
def test_an_unavailable_index_exits_four_with_one_line(cli, capsys) -> None:
    index = StubIndex(error=SearchIndexUnavailable("connection refused"))
    code, captured, _ = _run(cli, capsys, ["--version", "live"], index=index)
    assert code == 4
    _one_line(captured, "search_index_unavailable")
    assert "connection refused" in captured.err
    assert index.dropped == []


def test_a_drop_failure_exits_four_with_one_line(cli, capsys) -> None:
    class FailingDrop(StubIndex):
        def drop_collection(self, collection: str) -> None:
            raise SearchIndexUnavailable("Qdrant answered 503")

    index = FailingDrop(exists=True)
    code, captured, _ = _run(cli, capsys, ["--version", "live"], index=index)
    assert code == 4
    _one_line(captured, "search_index_unavailable")
    assert "503" in captured.err


def test_a_missing_version_is_an_argparse_error(cli, capsys) -> None:
    code, captured, _ = _run(
        cli,
        capsys,
        [],
        make_index=lambda url, key: pytest.fail("must not connect"),
    )
    assert code == 2
    _one_line(captured, "invalid_input")
