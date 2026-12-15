from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base typed exception for the application."""

    code: str = "APP_ERROR"
    status_code: int = 500

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class InvalidVideoUrlError(AppError):
    code = "INVALID_VIDEO_URL"
    status_code = 400


class VideoNotFoundError(AppError):
    code = "VIDEO_NOT_FOUND"
    status_code = 404


class JobNotFoundError(AppError):
    code = "JOB_NOT_FOUND"
    status_code = 404


class CaptionsUnavailableError(AppError):
    """Raised when a video has no accessible captions, triggering local Rust fallback."""

    code = "CAPTIONS_UNAVAILABLE"
    status_code = 422


class RustTranscriberError(AppError):
    code = "RUST_TRANSCRIBER_ERROR"
    status_code = 500


class TranscriptionError(AppError):
    code = "TRANSCRIPTION_ERROR"
    status_code = 500


class LiteratureApiError(AppError):
    code = "LITERATURE_API_ERROR"
    status_code = 502


class LLMConfigError(AppError):
    code = "LLM_CONFIG_ERROR"
    status_code = 500


class LLMRateLimitError(AppError):
    code = "LLM_RATE_LIMIT"
    status_code = 429


class GradingError(AppError):
    code = "GRADING_ERROR"
    status_code = 500


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "detail": exc.message},
    )
