"""Environment-driven API settings and the dev/test live-collection guard."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from rag.ports import parse_collection_name

DEFAULT_APP_ENV = "dev"
DEFAULT_CORS_ORIGINS = ("http://localhost:3000",)
DEFAULT_STORAGE_BUCKET = "rag-corpus-store"
DEFAULT_GCP_LOCATION = "asia-southeast1"
DEFAULT_INGEST_JOB_NAME = "ingest"
VALID_APP_ENVS = frozenset({"dev", "test", "prod"})
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1"})


@dataclass(frozen=True)
class Settings:
    """Runtime settings read once at config load."""

    app_env: str
    cors_origins: tuple[str, ...]
    cors_preview_regex: str | None
    supabase_url: str | None = None
    service_role_key: str | None = None
    database_url: str | None = None
    storage_bucket: str = DEFAULT_STORAGE_BUCKET
    supabase_access_token: str | None = None
    # Story 3.3b: the eval privilege switch; unset means every sent key is rejected.
    # repr=False keeps the secret out of logs and tracebacks that format settings.
    eval_key: str | None = field(default=None, repr=False)
    gcp_project: str | None = None
    gcp_location: str = DEFAULT_GCP_LOCATION
    ingest_job_name: str = DEFAULT_INGEST_JOB_NAME
    # Story 2.6b: DELETE retires or removes Qdrant points directly.
    qdrant_url: str | None = None
    qdrant_api_key: str | None = None

    def validate_collection(self, collection: str) -> str:
        """Return the Qdrant collection name after the one naming guard.

        Outside prod only the versions ``dev``/``test`` pass (``live__`` is reserved);
        prod accepts any valid ``{version}__{layout}__{tokenizer}`` name."""
        parse_collection_name(collection, self.app_env)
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


def _optional(raw: str | None) -> str | None:
    if raw is None:
        return None
    return raw.strip() or None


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
        service_role_key=_optional(source.get("SUPABASE_SERVICE_ROLE_KEY")),
        database_url=_optional(source.get("DATABASE_URL")),
        storage_bucket=_optional(source.get("STORAGE_BUCKET")) or DEFAULT_STORAGE_BUCKET,
        supabase_access_token=_optional(source.get("SUPABASE_ACCESS_TOKEN")),
        eval_key=_optional(source.get("EVAL_KEY")),
        gcp_project=_optional(source.get("GCP_PROJECT")),
        gcp_location=_optional(source.get("GCP_LOCATION")) or DEFAULT_GCP_LOCATION,
        ingest_job_name=_optional(source.get("INGEST_JOB_NAME")) or DEFAULT_INGEST_JOB_NAME,
        qdrant_url=_optional(source.get("QDRANT_URL")),
        qdrant_api_key=_optional(source.get("QDRANT_API_KEY")),
    )
