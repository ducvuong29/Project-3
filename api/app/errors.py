"""Guard error registry and the exception that renders it as ``{code, message_vi, retryable}``.

FastAPI's own ``HTTPException``/validation errors keep their ``{detail}`` shape."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from rag.contracts import ApiError, ApiErrorCode

MESSAGES_VI: dict[ApiErrorCode, str] = {
    ApiErrorCode.unauthorized: "Chưa đăng nhập. Đăng nhập để tiếp tục.",
    ApiErrorCode.forbidden: "Bạn không có quyền thực hiện việc này.",
    ApiErrorCode.internal: "Hệ thống đang gặp sự cố. Thử lại sau.",
}


class ApiErrorResponse(Exception):
    """Raise from a guard to return the ``ApiError`` body."""

    def __init__(
        self,
        status_code: int,
        code: ApiErrorCode,
        *,
        retryable: bool = False,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(f"{status_code} {code.value}")
        self.status_code = status_code
        self.error = ApiError(code=code, message_vi=MESSAGES_VI[code], retryable=retryable)
        self.headers = headers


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
    return JSONResponse(exc.error.model_dump(mode="json"), status_code=exc.status_code, headers=exc.headers)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiErrorResponse, _handle)  # type: ignore[arg-type]
