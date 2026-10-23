"""Environment-driven API settings and the dev/test live-collection guard."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

DEFAULT_APP_ENV = "dev"
DEFAULT_CORS_ORIGINS = ("http://localhost:3000",)
VALID_APP_ENVS = frozenset({"dev", "test", "prod"})
LIVE_COLLECTION_PREFIX = "live__"
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1"})


@dataclass(frozen=True)
class Settings:
    """Runtime settings read once at config load."""

    app_env: str
    cors_origins: tuple[str, ...]
    cors_preview_regex: str | None
    supabase_url: str | None = None

    def validate_collection(self, collection: str) -> str:
        """Return the Qdrant collection name, rejecting ``live__`` outside prod."""
        if self.app_env != "prod" and collection.startswith(LIVE_COLLECTION_PREFIX):
            raise ValueError(
                f"collection {collection!r} uses the reserved "
                f"{LIVE_COLLECTION_PREFIX!r} prefix but APP_ENV is {self.app_env!r}"
            )
        return collection


def _parse_origins(raw: str | None) -> tuple[str, ...]:
    if raw is None:
        return DEFAULT_CORS_ORIGINS
    origins: list[str] = []
    for part in raw.split(","):
        entry = part.strip()
        if not entry:
            continue
        if "*" in entry:
            raise ValueError(
                "CORS_ORIGINS must list explicit origins; '*' is not allowed"
            )
        try:
            parsed = urlsplit(entry)
        except ValueError as exc:
            raise ValueError(
                f"CORS origin {entry!r} is not a valid URL: {exc}"
            ) from exc
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(
                f"CORS origin {entry!r} must be an absolute http(s) origin"
            )
        if parsed.path or parsed.query or parsed.fragment:
            raise ValueError(
                f"CORS origin {entry!r} must not include a path, query, or fragment"
            )
        if parsed.username is not None or parsed.password is not None:
            raise ValueError(f"CORS origin {entry!r} must not include credentials")
        origins.append(f"{parsed.scheme.lower()}://{parsed.netloc.lower()}")
    return tuple(origins) if origins else DEFAULT_CORS_ORIGINS


def _parse_preview_regex(raw: str | None) -> str | None:
    if raw is None or not raw.strip():
        return None
    pattern = raw.strip()
    try:
        re.compile(pattern)
    except re.error as exc:
        raise ValueError(f"CORS_PREVIEW_REGEX is not a valid regex: {exc}") from exc
    return pattern


def _parse_supabase_url(raw: str | None) -> str | None:
    if raw is None or not raw.strip():
        return None
    entry = raw.strip()
    try:
        parsed = urlsplit(entry)
        hostname = parsed.hostname
        parsed.port  # noqa: B018 - raises ValueError on an invalid port
    except ValueError as exc:
        raise ValueError(f"SUPABASE_URL is not a valid URL: {exc}") from exc
    if parsed.scheme not in {"http", "https"} or not hostname:
        raise ValueError("SUPABASE_URL must be an absolute http(s) URL")
    if parsed.scheme == "http" and hostname not in LOCAL_HOSTS:
        raise ValueError("SUPABASE_URL must use https (http is allowed only for localhost)")
    if parsed.path not in ("", "/"):
        raise ValueError("SUPABASE_URL must not include a path")
    if parsed.query or parsed.fragment or parsed.username is not None:
        raise ValueError("SUPABASE_URL must not include a query, fragment, or credentials")
    return entry.rstrip("/")


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Build settings from the process environment (or an explicit mapping)."""
    source = os.environ if environ is None else environ
    app_env = (source.get("APP_ENV") or DEFAULT_APP_ENV).strip().lower()
    if app_env not in VALID_APP_ENVS:
        raise ValueError(
            f"APP_ENV must be one of {sorted(VALID_APP_ENVS)}, got {app_env!r}"
        )
    supabase_url = _parse_supabase_url(source.get("SUPABASE_URL"))
    if app_env == "prod" and supabase_url is None:
        raise ValueError("SUPABASE_URL is required when APP_ENV=prod")
    return Settings(
        app_env=app_env,
        cors_origins=_parse_origins(source.get("CORS_ORIGINS")),
        cors_preview_regex=_parse_preview_regex(source.get("CORS_PREVIEW_REGEX")),
        supabase_url=supabase_url,
    )
