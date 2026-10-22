"""Config-load behavior: APP_ENV, CORS sources, and the live__ guard."""

from __future__ import annotations

import pytest

from config.settings import load_settings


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
    settings = load_settings({"APP_ENV": "prod"})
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
