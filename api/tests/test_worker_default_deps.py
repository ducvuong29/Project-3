"""build_default_deps: real-adapter wiring from variables, with fakes for the three ports."""

from __future__ import annotations

import pytest

from adapters.object_store.fake import FakeObjectStore
from config.models import load_models_config
from app import ingest_deps
from rag.ingest import worker
from rag.ingest.stages import SEED_LAYOUTS

SECRET = "sk-very-secret-value"
KEY_VAR = {"deepinfra": "DEEPINFRA_API_KEY", "openai": "OPENAI_API_KEY"}[
    load_models_config().provider
]
FULL = {
    "DATABASE_URL": f"postgresql://u:{SECRET}@h/d",
    "QDRANT_URL": "http://q",
    "SUPABASE_URL": "https://x.supabase.co",
    "SUPABASE_SERVICE_ROLE_KEY": SECRET,
    KEY_VAR: SECRET,
}


def test_wires_adapters_with_seed_layouts_and_pinned_model() -> None:
    calls = {}
    store, index, embedder = FakeObjectStore(), object(), object()
    deps = ingest_deps.build_default_deps(
        {**FULL, "QDRANT_API_KEY": "k", "STORAGE_BUCKET": "b"},
        make_index=lambda url, key: calls.update(index=(url, key)) or index,
        make_store=lambda url, key, bucket: calls.update(store=(url, bucket)) or store,
        make_embedder=lambda source: embedder,
    )
    assert deps.index is index and deps.store is store and deps.embedder is embedder
    assert calls == {"index": ("http://q", "k"), "store": ("https://x.supabase.co", "b")}
    assert deps.layouts == SEED_LAYOUTS
    assert deps.models_config == load_models_config()
    assert deps.index_target is None  # main() resolves live__article_bc__word under APP_ENV=prod


def test_default_bucket_and_optional_qdrant_key() -> None:
    seen = {}
    ingest_deps.build_default_deps(
        FULL,
        make_index=lambda url, key: seen.update(key=key) or object(),
        make_store=lambda url, key, bucket: seen.update(bucket=bucket) or object(),
        make_embedder=lambda source: object(),
    )
    assert seen == {"key": None, "bucket": "rag-corpus-store"}


@pytest.mark.parametrize(
    "missing",
    ["DATABASE_URL", "QDRANT_URL", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", KEY_VAR],
)
def test_missing_variable_names_it_without_leaking_values(missing: str) -> None:
    values = {k: v for k, v in FULL.items() if k != missing}
    with pytest.raises(ValueError) as exc:
        ingest_deps.build_default_deps(
            values,
            make_index=lambda *a: object(),
            make_store=lambda *a: object(),
            make_embedder=lambda source: object(),
        )
    assert missing in str(exc.value) and SECRET not in str(exc.value)


def test_main_without_deps_and_missing_variables_exits_1_naming_only_variable(capsys) -> None:
    code = worker.main(
        [],
        environ={"APP_ENV": "dev", "DATABASE_URL": f"postgresql://u:{SECRET}@h/d"},
        deps_factory=ingest_deps.build_default_deps,
    )
    err = capsys.readouterr().err
    assert code == 1 and "QDRANT_URL is not set" in err and SECRET not in err
