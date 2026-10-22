"""FastAPI entrypoint for the Vietnamese legal RAG API."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import healthz
from config.settings import Settings, load_settings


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
    app.include_router(healthz.router)
    return app


app = create_app()
