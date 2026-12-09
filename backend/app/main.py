"""FastAPI application entrypoint with security, rate limiting, and logging middleware."""

import os
from pathlib import Path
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

    # 2. CORS Middleware - disable credentials cleanly when wildcard origin is configured
    allow_all_origins = "*" in settings.ALLOWED_ORIGINS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=not allow_all_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 3. Security & Access Middlewares (in reverse execution order for Starlette)
    rate_limiter = get_rate_limiter()
    app.add_middleware(RateLimitMiddleware, limiter=rate_limiter)
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=1_048_576)  # 1 MB limit
    app.add_middleware(RequestLoggingMiddleware)

    # 4. Health & readiness check endpoints
    @app.get("/health", tags=["Health"])
    async def health_check() -> dict[str, Any]:
        """Liveness check endpoint to verify server process status."""
        return {
            "status": "ok",
            "service": "github-code-explainer",
        }

    @app.get("/health/ready", tags=["Health"])
    async def readiness_check() -> dict[str, Any]:
        """Readiness endpoint verifying storage writability and non-secret runtime flags."""
        current = get_settings()
        chroma_dir = Path(current.CHROMA_PATH)
        chroma_dir.mkdir(parents=True, exist_ok=True)
        return {
            "status": "ready",
            "service": "github-code-explainer",
            "claude_model": current.CLAUDE_MODEL,
            "embedding_model": current.EMBEDDING_MODEL,
            "anthropic_configured": current.has_anthropic_api_key,
            "github_token_configured": bool(current.effective_github_token),
            "chroma_path_writable": os.access(chroma_dir, os.W_OK),
        }

    # 5. Mount repository routes
    app.include_router(repos_router)

    return app


app = create_app()
