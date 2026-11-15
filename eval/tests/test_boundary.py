"""Story 4.1: the eval harness talks to the API over HTTP only."""

from __future__ import annotations

import ast
from pathlib import Path

EVAL = Path(__file__).resolve().parents[1]
FORBIDDEN = ("api.rag.pipeline", "api.rag.stages", "rag.pipeline", "rag.stages")


def _imports(path: Path) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
            found += [f"{node.module}.{a.name}" for a in node.names]
    return found


def test_no_module_under_eval_imports_the_pipeline_or_its_stages():
    offenders = [
        f"{path.relative_to(EVAL)}: {name}"
        for path in EVAL.rglob("*.py")
        if "__pycache__" not in path.parts
        for name in _imports(path)
        if any(name == bad or name.startswith(bad + ".") for bad in FORBIDDEN)
    ]

    assert offenders == [], f"{len(offenders)} forbidden imports"
