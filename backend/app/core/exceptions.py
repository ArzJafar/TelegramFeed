"""Application exceptions."""

from typing import Any, Optional


class AppError(Exception):
    """Base application error."""

    def __init__(
        self,
        message: str,
        code: str = "app_error",
        status_code: int = 500,
        details: Optional[Any] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", details: Optional[Any] = None):
        super().__init__(message, code="not_found", status_code=404, details=details)


class ConflictError(AppError):
    def __init__(self, message: str = "Conflict", details: Optional[Any] = None):
        super().__init__(message, code="conflict", status_code=409, details=details)


class ValidationError(AppError):
    def __init__(self, message: str = "Validation error", details: Optional[Any] = None):
        super().__init__(message, code="validation_error", status_code=400, details=details)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Unauthorized", details: Optional[Any] = None):
        super().__init__(message, code="unauthorized", status_code=401, details=details)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Forbidden", details: Optional[Any] = None):
        super().__init__(message, code="forbidden", status_code=403, details=details)


class SyncError(AppError):
    def __init__(self, message: str = "Sync error", details: Optional[Any] = None):
        super().__init__(message, code="sync_error", status_code=502, details=details)
