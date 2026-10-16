"""FastAPI application entrypoint with security, rate limiting, and logging middleware."""

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.dependencies import get_rate_limiter
from app.api.middleware import (
    RateLimitMiddleware,
    RequestLoggingMiddleware,
    RequestSizeLimitMiddleware,
    register_error_handlers,
)
from app.api.routes import router as repos_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the FastAPI application with all middleware and handlers."""
    settings = get_settings()

    app = FastAPI(
        title="GitHub Code Repo Explainer API",
        description=(
            "RAG-powered backend service for indexing GitHub repositories and "
            "answering technical questions with line citations."
        ),
        version="0.1.0",
    )

    # 1. Register uniform error response handlers
    register_error_handlers(app)

    # 2. CORS Middleware - restricted to configured ALLOWED_ORIGINS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 3. Security & Access Middlewares (in reverse execution order for Starlette)
    rate_limiter = get_rate_limiter()
    app.add_middleware(RateLimitMiddleware, limiter=rate_limiter)
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=1_048_576)  # 1 MB limit
    app.add_middleware(RequestLoggingMiddleware)

    # 4. Health check endpoint
    @app.get("/health", tags=["Health"])
    async def health_check() -> dict[str, Any]:
        """Health check endpoint to verify server status."""
        return {
            "status": "ok",
            "service": "github-code-explainer",
        }

    # 5. Mount repository routes
    app.include_router(repos_router)

    return app


app = create_app()
