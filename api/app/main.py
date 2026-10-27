"""FastAPI entrypoint for the Vietnamese legal RAG API."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.deps.auth import JwtVerifier
from app.errors import install_error_handlers
from app.routes import documents, domains, healthz
from config.settings import Settings, load_settings


logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application, taking every CORS origin from settings."""
    settings = settings if settings is not None else load_settings()
    app = FastAPI(title="Vietnamese Legal RAG API")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_origin_regex=settings.cors_preview_regex,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.settings = settings
    if settings.supabase_url is None:
        logger.warning("SUPABASE_URL is not set; guarded routes will answer 500")
        app.state.verifier = None
    else:
        app.state.verifier = JwtVerifier.from_supabase_url(settings.supabase_url)
    install_error_handlers(app)
    app.include_router(healthz.router)
    app.include_router(domains.router)
    app.include_router(documents.router)
    return app


app = create_app()
