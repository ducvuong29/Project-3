"""FastAPI entrypoint for the Vietnamese legal RAG API."""

from __future__ import annotations

import logging
from functools import lru_cache

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.deps.auth import JwtVerifier
from app.errors import install_error_handlers
from app.routes import articles, ask, conversations, crawl_candidates, documents, domains, healthz
from config.models import ConfigError
from config.settings import Settings, load_settings
from rag.config import load_rungs
from rag.tokens import DeepSeekTokenCounter


logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _token_counter() -> DeepSeekTokenCounter:
    """Parse the 7.5MB tokenizer once per process, not once per app or request."""
    return DeepSeekTokenCounter()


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
    try:
        app.state.rungs = load_rungs()
    except ConfigError as exc:
        logger.error("rung registry failed to load: %s", exc)
        app.state.rungs = None
    app.state.token_counter = _token_counter()
    app.include_router(healthz.router)
    app.include_router(domains.router)
    app.include_router(articles.router)
    app.include_router(documents.router)
    app.include_router(crawl_candidates.router)
    app.include_router(ask.router)
    app.include_router(conversations.router)
    return app


app = create_app()
