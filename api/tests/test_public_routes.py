"""The public-route allowlist as a test: every other served route must carry a guard."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any

from fastapi import APIRouter, Depends, FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.dependencies.utils import get_dependant
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.deps.auth import require_admin, require_user
from app.main import create_app
from config.settings import load_settings

PUBLIC_ROUTES = frozenset(
    ("GET", path)
    for path in (
        "/healthz",
        "/v1/domains",
        "/v1/articles/{chunk_id}",
        "/openapi.json",
        "/docs",
        "/docs/oauth2-redirect",
        "/redoc",
    )
) | frozenset(("HEAD", path) for path in ("/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"))
GUARDS = frozenset({require_user, require_admin})


def _has_guard(dependant: Dependant) -> bool:
    return any(dep.call in GUARDS or _has_guard(dep) for dep in dependant.dependencies)


def _context_has_guard(context: Any) -> bool:
    """Router-level ``dependencies=[...]`` collected by ``include_router``."""
    return any(
        dep.dependency in GUARDS or _has_guard(get_dependant(path="", call=dep.dependency))
        for dep in (context.dependencies if context is not None else [])
    )


def _walk(routes: Iterable[Any], context: Any) -> Iterator[tuple[str, str, bool]]:
    """Yield ``(path, guarded)`` for every route, descending into included routers.

    FastAPI 0.159 keeps ``include_router`` lazy: ``app.routes`` holds ``_IncludedRouter``
    objects that carry the include context (prefix + router-level dependencies).
    """
    for route in routes:
        child = getattr(route, "include_context", None)
        if child is not None:
            merged = child if context is None else context.combine(child)
            yield from _walk(route.original_router.routes, merged)
        elif isinstance(route, APIRoute):
            path = context.path_for(route) if context is not None else route.path
            guarded = _has_guard(route.dependant) or _context_has_guard(context)
            for method in sorted(route.methods or ()):
                yield method, path, guarded
        elif hasattr(route, "path"):
            for method in sorted(getattr(route, "methods", None) or ("GET",)):
                yield method, route.path, False


def unguarded_routes(app: FastAPI) -> list[str]:
    """Paths served without a guard dependency that are not on the allowlist."""
    return sorted(
        f"{method} {path}"
        for method, path, guarded in _walk(app.routes, None)
        if not guarded and (method, path) not in PUBLIC_ROUTES
    )


def _app() -> FastAPI:
    return create_app(load_settings({"APP_ENV": "test"}))


def test_served_app_has_no_unguarded_route_outside_the_allowlist() -> None:
    assert unguarded_routes(_app()) == []


def test_unguarded_route_is_reported_by_name() -> None:
    app = _app()

    @app.get("/v1/x")
    def x() -> dict[str, str]:
        return {}

    assert unguarded_routes(app) == ["GET /v1/x"]


def test_unguarded_post_on_an_allowlisted_path_is_reported() -> None:
    app = _app()

    @app.post("/v1/domains")
    def post_domains() -> dict[str, str]:
        return {}

    assert unguarded_routes(app) == ["POST /v1/domains"]


def test_unguarded_included_router_route_is_reported_with_its_prefix() -> None:
    app = _app()
    router = APIRouter()

    @router.get("/x")
    def x() -> dict[str, str]:
        return {}

    app.include_router(router, prefix="/v1")
    assert unguarded_routes(app) == ["GET /v1/x"]


def test_router_level_and_nested_guards_count() -> None:
    app = _app()
    router = APIRouter(dependencies=[Depends(require_user)])

    @router.get("/v1/a")
    def a() -> dict[str, str]:
        return {}

    app.include_router(router)

    def nested(_: object = Depends(require_admin)) -> None:
        return None

    @app.get("/v1/b", dependencies=[Depends(nested)])
    def b() -> dict[str, str]:
        return {}

    assert unguarded_routes(app) == []


def test_healthz_is_public() -> None:
    assert TestClient(_app()).get("/healthz").status_code == 200
