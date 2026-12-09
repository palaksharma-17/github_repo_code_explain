"""Middleware for rate limiting, request size limits, logging, and consistent errors."""

import logging
import re
import time

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

logger = logging.getLogger("api.access")

# Sensitive header keys that must never appear in logs
SENSITIVE_HEADERS = {"authorization", "x-api-key", "cookie", "set-cookie", "token"}


def create_error_response(
    status_code: int,
    code: str,
    message: str,
    details: object | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Produce a uniform error response envelope across all API errors."""
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details,
            }
        },
        headers=headers,
    )


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Enforce maximum body size on incoming requests."""

    def __init__(self, app: ASGIApp, max_bytes: int = 1_048_576) -> None:  # 1 MB default
        super().__init__(app)
        self.max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > self.max_bytes:
                    return create_error_response(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        code="PAYLOAD_TOO_LARGE",
                        message=(
                            f"Request payload exceeds the maximum allowed size of "
                            f"{self.max_bytes} bytes."
                        ),
                    )
            except ValueError:
                pass

        return await call_next(request)


class InMemoryRateLimiter:
    """Sliding-window per-IP rate limiter."""

    def __init__(self, max_requests: int = 60, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._history: dict[str, list[float]] = {}

    def is_allowed(self, client_ip: str) -> tuple[bool, int]:
        """Check if request from client_ip is permitted.

        Returns:
            Tuple of (allowed: bool, retry_after_seconds: int)
        """
        now = time.time()
        window_start = now - self.window_seconds

        timestamps = self._history.setdefault(client_ip, [])
        # Prune timestamps outside current sliding window
        valid_timestamps = [ts for ts in timestamps if ts > window_start]
        self._history[client_ip] = valid_timestamps

        if len(valid_timestamps) >= self.max_requests:
            oldest_in_window = valid_timestamps[0]
            retry_after = max(1, int(oldest_in_window + self.window_seconds - now))
            return False, retry_after

        self._history[client_ip].append(now)
        return True, 0

    def reset(self) -> None:
        """Clear rate limiter history (useful in test teardown)."""
        self._history.clear()


def _extract_client_ip(request: Request) -> str:
    """Resolve client IP, respecting X-Forwarded-For behind reverse proxies."""
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enforce per-IP request frequency caps."""

    def __init__(self, app: ASGIApp, limiter: InMemoryRateLimiter) -> None:
        super().__init__(app)
        self.limiter = limiter

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Health & readiness probes are always permitted
        if request.url.path in ("/health", "/health/ready"):
            return await call_next(request)

        limiter = getattr(request.app.state, "rate_limiter", self.limiter)
        client_ip = _extract_client_ip(request)

        allowed, retry_after = limiter.is_allowed(client_ip)
        if not allowed:
            return create_error_response(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                code="RATE_LIMIT_EXCEEDED",
                message=f"Rate limit exceeded. Try again in {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log incoming HTTP requests while strictly redacting sensitive tokens and headers."""

    def _sanitize_path(self, path: str) -> str:
        """Redact potential tokens or API keys appearing in query parameters."""
        return re.sub(r"(token|key|secret)=[^&]+", r"\1=[REDACTED]", path, flags=re.IGNORECASE)

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start_time = time.perf_counter()
        client_ip = _extract_client_ip(request)
        safe_path = self._sanitize_path(str(request.url.path))

        response = await call_next(request)

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        logger.info(
            f"{request.method} {safe_path} - status={response.status_code} "
            f"ip={client_ip} duration={duration_ms}ms"
        )
        return response


def register_error_handlers(app: FastAPI) -> None:
    """Register custom exception handlers on FastAPI application for consistent error envelope."""

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            409: "CONFLICT",
            413: "PAYLOAD_TOO_LARGE",
            422: "UNPROCESSABLE_ENTITY",
            429: "TOO_MANY_REQUESTS",
            500: "INTERNAL_SERVER_ERROR",
            502: "BAD_GATEWAY",
        }
        code = code_map.get(exc.status_code, "ERROR")
        return create_error_response(
            status_code=exc.status_code,
            code=code,
            message=str(exc.detail),
            headers=dict(exc.headers) if exc.headers else None,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = exc.errors()
        message = "Request validation failed"
        if errors:
            first_err = errors[0]
            loc = " -> ".join(str(part) for part in first_err.get("loc", []))
            message = f"{loc}: {first_err.get('msg', 'Invalid value')}"

        return create_error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="VALIDATION_ERROR",
            message=message,
            details=errors,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.error(f"Unhandled server error: {exc}", exc_info=True)
        return create_error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected server error occurred.",
        )
