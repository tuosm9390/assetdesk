from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class AppException(Exception):
    def __init__(
        self,
        message: str,
        *,
        code: str = "APP_ERROR",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        detail: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.detail = detail


class UnauthorizedError(AppException):
    def __init__(self, message: str = "인증이 필요합니다.", code: str = "UNAUTHORIZED") -> None:
        super().__init__(message, code=code, status_code=status.HTTP_401_UNAUTHORIZED)


class ForbiddenError(AppException):
    def __init__(self, message: str = "접근 권한이 없습니다.", code: str = "FORBIDDEN") -> None:
        super().__init__(message, code=code, status_code=status.HTTP_403_FORBIDDEN)


class NotFoundError(AppException):
    def __init__(
        self, message: str = "요청한 리소스를 찾을 수 없습니다.", code: str = "NOT_FOUND"
    ) -> None:
        super().__init__(message, code=code, status_code=status.HTTP_404_NOT_FOUND)


class ConflictError(AppException):
    def __init__(
        self, message: str = "리소스 상태 충돌이 발생했습니다.", code: str = "CONFLICT"
    ) -> None:
        super().__init__(message, code=code, status_code=status.HTTP_409_CONFLICT)


class BadRequestError(AppException):
    def __init__(self, message: str = "잘못된 요청입니다.", code: str = "BAD_REQUEST") -> None:
        super().__init__(message, code=code, status_code=status.HTTP_400_BAD_REQUEST)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppException)
    async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
        payload: dict[str, Any] = {
            "code": exc.code,
            "message": exc.message,
        }
        if exc.detail is not None:
            payload["detail"] = exc.detail
        return JSONResponse(status_code=exc.status_code, content=payload)
