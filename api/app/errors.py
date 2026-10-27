"""The exception that renders ``{code, message_vi, retryable}``.

The Vietnamese catalog lives in :mod:`rag.messages_vi`; this module only looks strings
up. FastAPI's own ``HTTPException``/validation errors keep their ``{detail}`` shape."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from rag import messages_vi
from rag.contracts import ApiError, ApiErrorCode


class ApiErrorResponse(Exception):
    """Raise from a guard or route to return the ``ApiError`` body.

    ``extra`` merges additional keys into the envelope (e.g. ``existing`` on 409)."""

    def __init__(
        self,
        status_code: int,
        code: ApiErrorCode,
        *,
        retryable: bool = False,
        headers: dict[str, str] | None = None,
        message_vi: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(f"{status_code} {code.value}")
        self.status_code = status_code
        self.error = ApiError(
            code=code,
            message_vi=messages_vi.message(code) if message_vi is None else message_vi,
            retryable=retryable,
        )
        self.headers = headers
        self.extra = dict(extra or {})


def unauthorized() -> ApiErrorResponse:
    return ApiErrorResponse(401, ApiErrorCode.unauthorized, headers={"WWW-Authenticate": "Bearer"})


def forbidden() -> ApiErrorResponse:
    return ApiErrorResponse(403, ApiErrorCode.forbidden)


def unavailable() -> ApiErrorResponse:
    """The key set could not be fetched; the caller may retry."""
    return ApiErrorResponse(503, ApiErrorCode.internal, retryable=True)


def misconfigured() -> ApiErrorResponse:
    return ApiErrorResponse(500, ApiErrorCode.internal)


async def _handle(_: Request, exc: ApiErrorResponse) -> JSONResponse:
    payload = exc.error.model_dump(mode="json")
    payload.update(exc.extra)
    return JSONResponse(payload, status_code=exc.status_code, headers=exc.headers)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiErrorResponse, _handle)  # type: ignore[arg-type]
