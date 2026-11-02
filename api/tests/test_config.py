"""Config-load behavior: APP_ENV, CORS sources, and the live__ guard."""

from __future__ import annotations

import pytest

from config.settings import load_settings

PROD_URL = "https://abc.supabase.co"


def test_defaults() -> None:
    settings = load_settings({})
    assert settings.app_env == "dev"
    assert settings.cors_origins == ("http://localhost:3000",)
    assert settings.cors_preview_regex is None


def test_app_env_is_normalized() -> None:
    assert load_settings({"APP_ENV": " DEV "}).app_env == "dev"


def test_unknown_app_env_is_rejected() -> None:
    with pytest.raises(ValueError, match="APP_ENV"):
        load_settings({"APP_ENV": "staging"})


@pytest.mark.parametrize("app_env", ["dev", "test"])
def test_live_collection_is_rejected_outside_prod(app_env: str) -> None:
    settings = load_settings({"APP_ENV": app_env})
    with pytest.raises(ValueError, match="live__"):
        settings.validate_collection("live__article_bc__word")
    for collection in ("dev__article_bc__word", "test__article_bc__word"):
        assert settings.validate_collection(collection) == collection


def test_live_collection_is_allowed_in_prod() -> None:
    settings = load_settings({"APP_ENV": "prod", "SUPABASE_URL": PROD_URL})
    assert settings.validate_collection("live__article_bc__word") == (
        "live__article_bc__word"
    )


def test_cors_origins_are_read_from_env() -> None:
    settings = load_settings(
        {
            "CORS_ORIGINS": "http://localhost:3000, https://rag.vercel.app ,",
        }
    )
    assert settings.cors_origins == (
        "http://localhost:3000",
        "https://rag.vercel.app",
    )


def test_cors_origins_are_normalized() -> None:
    settings = load_settings(
        {"CORS_ORIGINS": "HTTPS://RAG.Vercel.App, http://LOCALHOST:3000"}
    )
    assert settings.cors_origins == (
        "https://rag.vercel.app",
        "http://localhost:3000",
    )


@pytest.mark.parametrize(
    "origin",
    [
        "https://rag.vercel.app/",
        "https://rag.vercel.app/app",
        "https://rag.vercel.app?x=1",
        "https://rag.vercel.app#app",
        "https://*.vercel.app",
        "ftp://rag.vercel.app",
        "rag.vercel.app",
    ],
)
def test_invalid_cors_origins_are_rejected(origin: str) -> None:
    with pytest.raises(ValueError, match="CORS origin|CORS_ORIGINS"):
        load_settings({"CORS_ORIGINS": origin})


def test_wide_cors_is_rejected() -> None:
    with pytest.raises(ValueError, match="\\*"):
        load_settings({"CORS_ORIGINS": "*"})


def test_blank_cors_origins_fall_back_to_default() -> None:
    assert load_settings({"CORS_ORIGINS": " , "}).cors_origins == (
        "http://localhost:3000",
    )


def test_preview_regex_absent_is_none() -> None:
    assert load_settings({}).cors_preview_regex is None


def test_preview_regex_present_is_kept() -> None:
    pattern = r"https://rag-web-[a-z0-9-]+\.vercel\.app"
    assert load_settings({"CORS_PREVIEW_REGEX": pattern}).cors_preview_regex == pattern


def test_blank_preview_regex_is_none() -> None:
    assert load_settings({"CORS_PREVIEW_REGEX": "  "}).cors_preview_regex is None


def test_invalid_preview_regex_is_rejected() -> None:
    with pytest.raises(ValueError, match="CORS_PREVIEW_REGEX"):
        load_settings({"CORS_PREVIEW_REGEX": "("})


def test_supabase_url_defaults_to_none() -> None:
    assert load_settings({}).supabase_url is None
    assert load_settings({"SUPABASE_URL": "  "}).supabase_url is None


@pytest.mark.parametrize(
    "raw",
    ["https://abc.supabase.co", "http://localhost:54321", "http://127.0.0.1:54321"],
)
def test_supabase_url_accepts_https_and_local_http(raw: str) -> None:
    assert load_settings({"SUPABASE_URL": raw}).supabase_url == raw


def test_supabase_url_trailing_slash_is_stripped() -> None:
    assert load_settings({"SUPABASE_URL": "https://abc.supabase.co/"}).supabase_url == (
        "https://abc.supabase.co"
    )


@pytest.mark.parametrize(
    "raw", ["http://abc.supabase.co", "abc.supabase.co", "ftp://abc.supabase.co", "https://",
        "https://abc.supabase.co/foo", "https://abc.supabase.co?x=1",
        "https://abc.supabase.co#f", "https://u:p@abc.supabase.co",
        "https://abc.supabase.co:badport",
    ]
)
def test_supabase_url_rejects_insecure_or_relative(raw: str) -> None:
    with pytest.raises(ValueError, match="SUPABASE_URL"):
        load_settings({"SUPABASE_URL": raw})


def test_prod_requires_supabase_url() -> None:
    with pytest.raises(ValueError, match="SUPABASE_URL is required"):
        load_settings({"APP_ENV": "prod"})


@pytest.mark.parametrize(
    "name",
    [
        "article_bc__word",  # two segments
        "dev__article_bc__word__x",  # four segments
        "dev__unknown__word",
        "dev__article_bc__chars",
        "ab__article_bc__word",  # version too short
        "Dev__article_bc__word",
    ],
)
def test_malformed_collection_names_are_rejected(name: str) -> None:
    with pytest.raises(ValueError):
        load_settings({"APP_ENV": "dev"}).validate_collection(name)


@pytest.mark.parametrize("app_env", ["dev", "test"])
def test_frozen_version_collection_is_rejected_outside_prod(app_env: str) -> None:
    with pytest.raises(ValueError, match="only versions dev, test"):
        load_settings({"APP_ENV": app_env}).validate_collection("v2026-10__article_bc__word")


def test_frozen_version_collection_is_allowed_in_prod() -> None:
    settings = load_settings({"APP_ENV": "prod", "SUPABASE_URL": PROD_URL})
    assert settings.validate_collection("v2026-10__fixed__syllable") == "v2026-10__fixed__syllable"
    with pytest.raises(ValueError):
        settings.validate_collection("bad__version__article_bc__word")


def test_upload_settings_default_to_unset_or_pinned_values() -> None:
    settings = load_settings({})
    assert settings.service_role_key is None
    assert settings.database_url is None
    assert settings.storage_bucket == "rag-corpus-store"
    assert settings.supabase_access_token is None
    assert settings.gcp_project is None
    assert settings.gcp_location == "asia-southeast1"
    assert settings.ingest_job_name == "ingest"

    blank = load_settings(
        {"STORAGE_BUCKET": "  ", "GCP_LOCATION": " ", "INGEST_JOB_NAME": ""}
    )
    assert blank.storage_bucket == "rag-corpus-store"
    assert blank.gcp_location == "asia-southeast1"
    assert blank.ingest_job_name == "ingest"


def test_upload_settings_are_read_from_env() -> None:
    settings = load_settings(
        {
            "SUPABASE_SERVICE_ROLE_KEY": " service-role ",
            "DATABASE_URL": " postgresql://db/rag ",
            "STORAGE_BUCKET": "my-bucket",
            "SUPABASE_ACCESS_TOKEN": " mgmt-token ",
            "GCP_PROJECT": "my-project",
            "GCP_LOCATION": "europe-west1",
            "INGEST_JOB_NAME": "ingest-v2",
        }
    )
    assert settings.service_role_key == "service-role"
    assert settings.database_url == "postgresql://db/rag"
    assert settings.storage_bucket == "my-bucket"
    assert settings.supabase_access_token == "mgmt-token"
    assert settings.gcp_project == "my-project"
    assert settings.gcp_location == "europe-west1"
    assert settings.ingest_job_name == "ingest-v2"


def test_qdrant_settings_default_to_none() -> None:
    settings = load_settings({})
    assert settings.qdrant_url is None
    assert settings.qdrant_api_key is None
    blank = load_settings({"QDRANT_URL": "  ", "QDRANT_API_KEY": " "})
    assert blank.qdrant_url is None
    assert blank.qdrant_api_key is None


def test_qdrant_settings_are_read_from_env() -> None:
    settings = load_settings(
        {"QDRANT_URL": " http://localhost:6333 ", "QDRANT_API_KEY": " qdrant-key "}
    )
    assert settings.qdrant_url == "http://localhost:6333"
    assert settings.qdrant_api_key == "qdrant-key"


def test_eval_key_defaults_to_none() -> None:
    assert load_settings({}).eval_key is None
    assert load_settings({"EVAL_KEY": "  "}).eval_key is None


def test_eval_key_is_read_and_stripped() -> None:
    assert load_settings({"EVAL_KEY": " eval-secret "}).eval_key == "eval-secret"


def test_eval_key_is_absent_from_repr() -> None:
    settings = load_settings({"EVAL_KEY": " eval-secret "})
    assert settings.eval_key == "eval-secret"
    assert "eval-secret" not in repr(settings)
