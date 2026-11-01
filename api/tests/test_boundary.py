"""AD-7 import-boundary scan over the ``api/`` package.

Within ``api/``, only ``api/rag/text.py`` may import ``underthesea`` or
``unicodedata``, only files under ``api/adapters/`` may import ``qdrant_client``, only files
under ``api/adapters/object_store/`` may import ``supabase`` or ``storage3``, and no
``api/`` product module may import the frozen ``work`` tooling. Provider HTTP calls
(``httpx``) live under ``api/adapters/`` except the pre-existing ingestion trigger, and the
provider SDK roots (``openai``, ``deepseek``, ``jina``) are adapter-only. The scan covers
``api/**/*.py`` (skipping dot-directories and the ``tests/``/``integration_tests/`` roots),
not other trees. It is AST-based, so
comments and docstrings that mention these names are ignored, and it follows
literal-string ``importlib.import_module(...)`` / ``__import__(...)`` calls,
including aliased imports; dynamically computed module names cannot be resolved
statically.
"""

from __future__ import annotations

import ast
import uuid
from pathlib import Path

from adapters.search_index.qdrant import build_filter
from rag.ports import SearchFilter

API_ROOT = Path(__file__).resolve().parents[1]
TEXT_MODULE = API_ROOT / "rag" / "text.py"

# Shared by the scanner and the tests; never duplicate this map elsewhere.
# Import root -> relative-path prefixes (posix) that may import it; a prefix ending in "/"
# allows a directory tree, otherwise it names exactly one file.
ALLOWED_IMPORTERS = {
    "underthesea": ("rag/text.py",),
    "unicodedata": ("rag/text.py",),
    "qdrant_client": ("adapters/",),
    "supabase": ("adapters/object_store/",),
    "storage3": ("adapters/object_store/",),
    "httpx": ("adapters/", "rag/ingest/trigger.py"),
    "openai": ("adapters/",),
    "deepseek": ("adapters/",),
    "jina": ("adapters/",),
}
FORBIDDEN_ROOTS = tuple(ALLOWED_IMPORTERS)
WORK_ROOT = "work"
# Only these top-level test roots are exempt, not every directory named "tests".
EXCLUDED_TOP_LEVEL = frozenset({"tests", "integration_tests"})
IMPORT_CALLS = frozenset({"import_module", "__import__"})


def _root(module: str) -> str:
    return module.split(".", 1)[0]


def _iter_sources(root: Path = API_ROOT):
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if relative.parts[0] in EXCLUDED_TOP_LEVEL:
            continue
        yield path, relative


def _call_aliases(tree: ast.AST) -> set[str]:
    """Names under which ``import_module``/``__import__`` can be called."""
    aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in {"importlib", "builtins"}:
                    bound = alias.asname or alias.name
                    target = "import_module" if alias.name == "importlib" else "__import__"
                    aliases.add(f"{bound}.{target}")
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            for alias in node.names:
                if (node.module == "importlib" and alias.name == "import_module") or (
                    node.module == "builtins" and alias.name == "__import__"
                ):
                    aliases.add(alias.asname or alias.name)
    return aliases


def _callee_name(function: ast.expr) -> str | None:
    if isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name):
        return f"{function.value.id}.{function.attr}"
    if isinstance(function, ast.Attribute):
        return function.attr
    if isinstance(function, ast.Name):
        return function.id
    return None


def _imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    call_names = set(IMPORT_CALLS) | _call_aliases(tree)
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                modules.append(node.module)
        elif isinstance(node, ast.Call) and node.args:
            if _callee_name(node.func) in call_names:
                first = node.args[0]
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    modules.append(first.value)
    return modules


def _violations(root: Path = API_ROOT) -> list[tuple[str, str]]:
    violations: list[tuple[str, str]] = []
    for path, relative in _iter_sources(root):
        for module in _imported_modules(path):
            root_name = _root(module)
            allowed = ALLOWED_IMPORTERS.get(root_name)
            outside = allowed is not None and not any(
                relative.as_posix().startswith(prefix) if prefix.endswith("/") else relative.as_posix() == prefix
                for prefix in allowed
            )
            if outside or root_name == WORK_ROOT:
                violations.append((relative.as_posix(), module))
    return violations


def test_api_import_graph_obeys_ad7():
    assert _violations() == []


def test_text_module_really_imports_the_two_dependencies():
    # Guards the scan itself: text.py is expected to be the one allowed importer.
    modules = {_root(module) for module in _imported_modules(TEXT_MODULE)}
    assert {"underthesea", "unicodedata"} <= modules


def test_qdrant_adapter_really_imports_qdrant_client():
    # Guards the scan itself: the adapter is expected to be an allowed importer.
    adapter = API_ROOT / "adapters" / "search_index" / "qdrant.py"
    assert "qdrant_client" in {_root(module) for module in _imported_modules(adapter)}


def test_scan_flags_importlib_and_dunder_import_strings(tmp_path):
    (tmp_path / "bad.py").write_text(
        'import importlib\n'
        'importlib.import_module("underthesea.word_tokenize")\n'
        '__import__("work.tools.article_pages")\n',
        encoding="utf-8",
    )
    assert _violations(tmp_path) == [
        ("bad.py", "underthesea.word_tokenize"),
        ("bad.py", "work.tools.article_pages"),
    ]


def test_scan_flags_aliased_import_calls(tmp_path):
    (tmp_path / "bad.py").write_text(
        'from importlib import import_module as load\n'
        'import importlib as il\n'
        'import builtins as b\n'
        'from builtins import __import__ as imp\n'
        'load("underthesea.word_tokenize")\n'
        'il.import_module("work.tools.article_pages")\n'
        'b.__import__("unicodedata")\n'
        'imp("work")\n',
        encoding="utf-8",
    )
    assert _violations(tmp_path) == [
        ("bad.py", "underthesea.word_tokenize"),
        ("bad.py", "work.tools.article_pages"),
        ("bad.py", "unicodedata"),
        ("bad.py", "work"),
    ]


def test_scan_only_allows_the_text_module_to_import_the_dependencies(tmp_path):
    (tmp_path / "rag").mkdir()
    (tmp_path / "rag" / "text.py").write_text(
        "import unicodedata\nfrom underthesea import word_tokenize\n", encoding="utf-8")
    assert _violations(tmp_path) == []
    (tmp_path / "rag" / "other.py").write_text("import underthesea\n", encoding="utf-8")
    assert _violations(tmp_path) == [("rag/other.py", "underthesea")]


def test_scan_skips_dot_directories_and_the_two_test_roots(tmp_path):
    for directory, source in [
        (".venv", "import underthesea\n"),
        ("tests", "import underthesea\n"),
        ("integration_tests", "import work.tools.textutil\n"),
        ("pkg/.hidden", "import unicodedata\n"),
    ]:
        target = tmp_path / directory
        target.mkdir(parents=True)
        (target / "bad.py").write_text(source, encoding="utf-8")
    assert _violations(tmp_path) == []


def test_scan_allows_qdrant_client_only_under_adapters(tmp_path):
    (tmp_path / "adapters" / "search_index").mkdir(parents=True)
    (tmp_path / "adapters" / "search_index" / "qdrant.py").write_text(
        "from qdrant_client import QdrantClient\n", encoding="utf-8")
    assert _violations(tmp_path) == []
    (tmp_path / "rag").mkdir()
    (tmp_path / "rag" / "search.py").write_text("import qdrant_client.http\n", encoding="utf-8")
    (tmp_path / "app.py").write_text(
        'import importlib\nimportlib.import_module("qdrant_client")\n', encoding="utf-8")
    assert _violations(tmp_path) == [("app.py", "qdrant_client"), ("rag/search.py", "qdrant_client.http")]


def test_scan_text_module_allowance_is_one_file_not_a_prefix(tmp_path):
    (tmp_path / "rag").mkdir()
    (tmp_path / "rag" / "text.py").write_text("import unicodedata\n", encoding="utf-8")
    (tmp_path / "rag" / "text.py.bak.py").write_text("import unicodedata\n", encoding="utf-8")
    assert _violations(tmp_path) == [("rag/text.py.bak.py", "unicodedata")]


def test_object_store_adapter_really_imports_supabase_and_storage3():
    adapter = API_ROOT / "adapters" / "object_store" / "supabase.py"
    roots = {_root(module) for module in _imported_modules(adapter)}
    assert {"supabase", "storage3"} <= roots


def test_scan_allows_supabase_and_storage3_only_under_the_object_store_adapter(tmp_path):
    (tmp_path / "adapters" / "object_store").mkdir(parents=True)
    (tmp_path / "adapters" / "object_store" / "supabase.py").write_text(
        "from supabase import create_client\nimport storage3\n", encoding="utf-8")
    (tmp_path / "adapters" / "search_index").mkdir()
    (tmp_path / "adapters" / "search_index" / "x.py").write_text("import supabase\n", encoding="utf-8")
    (tmp_path / "rag").mkdir()
    (tmp_path / "rag" / "y.py").write_text("from storage3.exceptions import StorageException\n", encoding="utf-8")
    assert _violations(tmp_path) == [
        ("adapters/search_index/x.py", "supabase"),
        ("rag/y.py", "storage3.exceptions"),
    ]


SYNC_SOURCES = (
    API_ROOT / "rag" / "index_sync.py",
    API_ROOT.parent / "scripts" / "sync_check.py",
    API_ROOT.parent / "scripts" / "rebuild_index.py",
)
SYNC_FORBIDDEN = ("rag.stages", "rag.pipeline", "pipeline", "adapters.embed")


def test_sync_and_rebuild_code_imports_no_stage_pipeline_or_embedder():
    for path in SYNC_SOURCES:
        modules = _imported_modules(path)
        assert modules, path
        bad = [m for m in modules if any(m == f or m.startswith(f + ".") for f in SYNC_FORBIDDEN)]
        assert bad == [], (path.name, bad)


INGEST_SOURCES = (
    API_ROOT / "rag" / "ingest" / "stages.py",
    API_ROOT / "rag" / "ingest" / "worker.py",
)
INGEST_FORBIDDEN = (
    "adapters",
    "rag.stages",
    "rag.pipeline",
    "pipeline",
    "work",
    "qdrant_client",
    "supabase",
    "storage3",
    "underthesea",
)


def test_ingest_worker_and_stages_import_only_ports_not_adapters_or_pipelines():
    for path in INGEST_SOURCES:
        assert path.is_file(), path
        modules = _imported_modules(path)
        assert modules, path
        bad = [m for m in modules if any(m == f or m.startswith(f + ".") for f in INGEST_FORBIDDEN)]
        assert bad == [], (path.name, bad)


def test_model_adapters_really_import_httpx() -> None:
    for relative in (
        "adapters/llm/deepseek.py",
        "adapters/llm/openai_checker.py",
        "adapters/rerank/jina.py",
    ):
        modules = _imported_modules(API_ROOT / relative)
        assert "httpx" in {_root(module) for module in modules}, relative


def test_scan_allows_httpx_only_under_adapters_and_the_ingest_trigger(tmp_path) -> None:
    (tmp_path / "adapters" / "llm").mkdir(parents=True)
    (tmp_path / "adapters" / "llm" / "deepseek.py").write_text(
        "import httpx\n", encoding="utf-8")
    (tmp_path / "rag" / "ingest").mkdir(parents=True)
    (tmp_path / "rag" / "ingest" / "trigger.py").write_text(
        "import httpx\n", encoding="utf-8")
    assert _violations(tmp_path) == []
    (tmp_path / "rag" / "routes.py").write_text("import httpx\n", encoding="utf-8")
    assert _violations(tmp_path) == [("rag/routes.py", "httpx")]


def test_scan_allows_provider_sdks_only_under_adapters(tmp_path) -> None:
    (tmp_path / "adapters" / "llm").mkdir(parents=True)
    (tmp_path / "adapters" / "llm" / "providers.py").write_text(
        "import openai\nimport deepseek\n", encoding="utf-8")
    (tmp_path / "adapters" / "rerank").mkdir()
    (tmp_path / "adapters" / "rerank" / "jina.py").write_text("import jina\n", encoding="utf-8")
    assert _violations(tmp_path) == []
    (tmp_path / "rag").mkdir()
    (tmp_path / "rag" / "generate.py").write_text("import deepseek\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("from openai import OpenAI\n", encoding="utf-8")
    (tmp_path / "rag" / "rank.py").write_text("import jina\n", encoding="utf-8")
    assert _violations(tmp_path) == [
        ("app.py", "openai"),
        ("rag/generate.py", "deepseek"),
        ("rag/rank.py", "jina"),
    ]


def test_ad5_default_search_filter_is_ready_only() -> None:
    built = build_filter(SearchFilter())
    assert not built.should
    assert len(built.must) == 1
    lifecycle = built.must[0]
    assert lifecycle.key == "lifecycle"
    assert lifecycle.match.value == "ready"


def test_ad5_verify_only_filter_adds_staging_for_the_tested_document() -> None:
    doc_id = uuid.uuid4()
    built = build_filter(SearchFilter(staging_doc_id=doc_id))
    assert len(built.must) == 1
    condition = built.must[0]
    assert condition.should is not None
    ready, staging = condition.should
    assert ready.key == "lifecycle" and ready.match.value == "ready"
    values = {part.key: part.match.value for part in staging.must}
    assert values == {"lifecycle": "staging", "doc_id": str(doc_id)}


def test_ad5_ask_filters_never_use_the_verify_only_form() -> None:
    for flt in (SearchFilter(), SearchFilter(domain="luat"), SearchFilter(doc_id=uuid.uuid4())):
        built = build_filter(flt)
        assert not built.should
        nested = [part for part in built.must if getattr(part, "should", None)]
        assert nested == []
        doc_conditions = [part for part in built.must if getattr(part, "key", None) == "doc_id"]
        if flt.doc_id is None:
            assert doc_conditions == []
