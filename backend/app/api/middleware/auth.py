"""
app/api/middleware/auth.py
--------------------------
FastAPI middleware for API key authentication.

Behaviour
---------
* If ``settings.API_KEY`` is an empty string, authentication is **disabled**
  (development / local mode).  A debug log is emitted on the first request to
  make the bypass visible in logs.
* Protected requests must carry the header ``X-API-Key: <key>``.
* All responses receive a ``X-Request-ID`` header generated from ``uuid4()``.
* The following paths are always accessible without authentication:
  - ``/health``  (and sub-paths e.g. ``/health/ready``)
  - ``/metrics``
  - ``/docs``
  - ``/redoc``
  - ``/openapi.json``
  - ``/`` (root info endpoint)
"""

from __future__ import annotations

import uuid
from typing import Sequence

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Paths that bypass authentication entirely
_PUBLIC_PATH_PREFIXES: Sequence[str] = (
    "/health",
    "/metrics",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/",  # root endpoint — exact match handled below
)


def _is_public_path(path: str) -> bool:
    """Return True if *path* should skip API key validation."""
    # Exact root path
    if path == "/":
        return True
    # Prefix-based check for everything else
    for prefix in _PUBLIC_PATH_PREFIXES:
        if prefix != "/" and path.startswith(prefix):
            return True
    return False


class APIKeyMiddleware(BaseHTTPMiddleware):
    """
    Starlette middleware that enforces API key authentication.

    The middleware:
    1. Attaches a ``X-Request-ID`` UUID header to **every** response.
    2. Skips authentication for public paths.
    3. When auth is enabled, validates the ``X-API-Key`` header against
       the ``API_KEY`` application setting.
    4. Returns ``HTTP 401`` with a JSON body for missing or invalid keys.
    """

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)
        self._settings = get_settings()
        if not self._settings.auth_enabled:
            logger.warning(
                "API key authentication is DISABLED. "
                "Set API_KEY in your environment to enable it.",
                mode="development",
            )

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Generate a unique request ID for every incoming request
        request_id = str(uuid.uuid4())

        # Attach it to the request state so downstream handlers can reference it
        request.state.request_id = request_id

        # Skip authentication for public / monitoring paths
        if _is_public_path(request.url.path):
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response

        # Authentication disabled in development mode
        if not self._settings.auth_enabled:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response

        # Validate the API key
        provided_key: str | None = request.headers.get("X-API-Key")

        if not provided_key:
            logger.warning(
                "Rejected request: missing X-API-Key header",
                path=request.url.path,
                method=request.method,
                request_id=request_id,
            )
            return JSONResponse(
                status_code=401,
                content={
                    "error": "Unauthorised",
                    "detail": "Missing X-API-Key header.",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id},
            )

        if provided_key != self._settings.API_KEY:
            logger.warning(
                "Rejected request: invalid API key",
                path=request.url.path,
                method=request.method,
                request_id=request_id,
            )
            return JSONResponse(
                status_code=401,
                content={
                    "error": "Unauthorised",
                    "detail": "Invalid API key.",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id},
            )

        # Key is valid — proceed
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
