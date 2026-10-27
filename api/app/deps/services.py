"""Request-scoped services for the documents admin routes (Story 2.6a).

The API is serverless: one request opens one short-lived psycopg connection and builds the
storage/quota adapters from settings. Missing configuration is a 500 ``internal`` (the
same ``misconfigured`` shape the auth guard uses), never a startup crash — the module-level
``app = create_app()`` must import without secrets.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial

import psycopg
from fastapi import Request

from adapters.object_store import supabase as object_store_adapter
from adapters.search_index import qdrant as qdrant_adapter
from adapters.storage_quota import supabase as storage_quota_adapter
from app.errors import misconfigured
from config.settings import Settings
from rag import documents_admin, upload
from rag.ingest.trigger import trigger_ingest
from rag.ports import SearchIndex


@dataclass(frozen=True)
class Services:
    deps: upload.UploadDeps
    index: SearchIndex | None = None
    app_env: str = "dev"

    @property
    def admin(self) -> documents_admin.AdminDeps:
        """The read/DELETE dependencies share the request's connection and store."""
        return documents_admin.AdminDeps(
            conn=self.deps.conn,
            store=self.deps.store,
            index=self.index,
            clock=self.deps.clock,
            app_env=self.app_env,
        )


def build_services(settings: Settings) -> Services:
    if not settings.supabase_url or not settings.service_role_key or not settings.database_url:
        raise misconfigured()
    conn = psycopg.connect(settings.database_url)
    try:
        store = object_store_adapter.connect(
            settings.supabase_url, settings.service_role_key, settings.storage_bucket
        )
        quota = storage_quota_adapter.connect(
            settings.supabase_url, settings.supabase_access_token or ""
        )
        index: SearchIndex | None = (
            qdrant_adapter.QdrantIndex(
                qdrant_adapter.connect(settings.qdrant_url, settings.qdrant_api_key)
            )
            if settings.qdrant_url
            else None
        )
    except Exception:
        conn.close()
        raise
    deps = upload.UploadDeps(
        conn=conn,
        store=store,
        quota=quota,
        clock=lambda: datetime.now(timezone.utc),
        trigger=partial(
            trigger_ingest,
            settings.gcp_project,
            settings.gcp_location,
            settings.ingest_job_name,
        ),
    )
    return Services(deps=deps, index=index, app_env=settings.app_env)


def get_services(request: Request) -> Iterator[Services]:
    services = build_services(request.app.state.settings)
    try:
        yield services
    finally:
        services.deps.conn.close()
