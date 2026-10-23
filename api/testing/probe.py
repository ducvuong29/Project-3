"""``create_app`` plus guarded probe routes, shared by the offline and dev suites."""

from __future__ import annotations

from fastapi import Depends, FastAPI

from app.deps.auth import Caller, JwtVerifier, require_admin, require_user
from app.main import create_app
from config.settings import Settings


def build_probe_app(settings: Settings, verifier: JwtVerifier | None = None) -> FastAPI:
    app = create_app(settings)
    if verifier is not None:
        app.state.verifier = verifier

    @app.get("/probe/user")
    def probe_user(caller: Caller = Depends(require_user)) -> dict[str, str]:
        return {"user_id": caller.user_id, "role": caller.role}

    @app.get("/probe/admin")
    def probe_admin(caller: Caller = Depends(require_admin)) -> dict[str, str]:
        return {"user_id": caller.user_id, "role": caller.role}

    return app
