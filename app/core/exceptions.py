"""Application-wide exception types and FastAPI handlers."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class APIError(Exception):
    """An expected, client-safe error with a stable machine code."""

    def __init__(self, status_code: int, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


class BadRequest(APIError):
    def __init__(self, message: str):
        super().__init__(status.HTTP_400_BAD_REQUEST, "bad_request", message)


class NotFound(APIError):
    def __init__(self, resource: str = "Resource"):
        super().__init__(status.HTTP_404_NOT_FOUND, "not_found", f"{resource} was not found.")


class Forbidden(APIError):
    def __init__(self, message: str = "You do not have permission to perform this action."):
        super().__init__(status.HTTP_403_FORBIDDEN, "forbidden", message)


class Unauthorized(APIError):
    def __init__(self, message: str = "Authentication required."):
        super().__init__(status.HTTP_401_UNAUTHORIZED, "unauthorized", message)


class Conflict(APIError):
    def __init__(self, message: str):
        super().__init__(status.HTTP_409_CONFLICT, "conflict", message)


class ValidationFailed(APIError):
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(status.HTTP_422_UNPROCESSABLE_ENTITY, "validation_error", message, details)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(APIError)
    async def _api_error_handler(_: Request, exc: APIError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
        )

    @app.exception_handler(Exception)
    async def _unhandled_handler(_: Request, exc: Exception) -> JSONResponse:
        # Never leak stack traces or internal details to clients.
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "Something went wrong."}},
        )
