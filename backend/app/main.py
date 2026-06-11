"""
app/main.py
-----------
FastAPI application entry-point for the SRE Copilot backend.

Application lifecycle
---------------------
1. ``lifespan`` context manager runs on startup and shutdown.
   - Startup: initialise logging, verify ChromaDB collection exists,
     log configuration summary.
   - Shutdown: graceful teardown log.

2. Middleware stack (outermost → innermost call order):
   CORSMiddleware → LoggingMiddleware → APIKeyMiddleware → route handler

3. Routers mounted under ``/api/v1/``:
   - ``/api/v1/chat``         – Streaming chat & session management
   - ``/api/v1/ingest``       – Document ingestion & knowledge-base search
   - ``/api/v1/incidents``    – Incident analysis
   - ``/api/v1/rca``          – RCA report generation
   - ``/api/v1/observability`` – Prometheus / Loki / Grafana proxy queries

4. Special mounts:
   - ``/metrics`` – Prometheus metrics (ASGI app)
   - ``/health``  – Health check router

5. Global 500 exception handler catches any unhandled exception and returns a
   structured JSON response without leaking internal details.
"""

from __future__ import annotations

import traceback
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict

import chromadb
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import make_asgi_app

from app.api.middleware.auth import APIKeyMiddleware
from app.api.middleware.logging import LoggingMiddleware
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.core.metrics import ERROR_COUNT

# ---------------------------------------------------------------------------
# Lazy router imports (keeps startup time low; avoids circular imports)
# ---------------------------------------------------------------------------
# Each router module is expected to expose a `router` attribute of type
# ``fastapi.APIRouter``.  Stub routers are created inline below if the
# real implementation files have not been written yet.
# ---------------------------------------------------------------------------

def _import_router(module_path: str, attr: str = "router") -> Any:
    """
    Attempt to import *attr* from *module_path*.

    Returns a minimal placeholder APIRouter on ImportError so that the
    application can still start even if some route modules are missing.
    """
    import importlib
    from fastapi import APIRouter

    try:
        mod = importlib.import_module(module_path)
        return getattr(mod, attr)
    except (ImportError, AttributeError) as exc:
        logger = get_logger(__name__)
        logger.warning(
            "Could not import router – using placeholder",
            target_module=module_path,
            error=str(exc),
        )
        placeholder = APIRouter()
        return placeholder


# ---------------------------------------------------------------------------
# Application settings & logger (module-level, after setup_logging is called)
# ---------------------------------------------------------------------------

settings = get_settings()

# Initialise logging early so that any import-time warnings are captured.
setup_logging(settings.LOG_LEVEL)

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    ASGI lifespan context manager.

    All startup logic runs before the first ``yield``; all shutdown logic runs
    after it.
    """
    # ---------------------------------------------------------------- startup
    logger.info(
        "Starting SRE Copilot",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        gemini_model=settings.GEMINI_MODEL,
        chroma_host=settings.CHROMA_HOST,
        chroma_port=settings.CHROMA_PORT,
        chroma_collection=settings.CHROMA_COLLECTION,
    )

    # Verify ChromaDB connectivity and ensure the collection exists
    try:
        chroma_client = chromadb.HttpClient(
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
        )
        chroma_client.heartbeat()  # raises if ChromaDB is unreachable
        chroma_client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            "ChromaDB ready",
            collection=settings.CHROMA_COLLECTION,
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
        )
    except Exception as exc:
        # Log but do NOT crash — ChromaDB may start later (e.g. in Docker Compose)
        logger.warning(
            "ChromaDB not reachable at startup – will retry on first request",
            error=str(exc),
            chroma_host=settings.CHROMA_HOST,
        )

    logger.info("SRE Copilot is ready to serve requests")

    yield  # ← application is running here

    # -------------------------------------------------------------- shutdown
    logger.info("SRE Copilot is shutting down gracefully")


# ---------------------------------------------------------------------------
# FastAPI application instance
# ---------------------------------------------------------------------------

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "AI-Powered SRE Copilot — a Retrieval-Augmented Generation (RAG) system "
        "that helps Site Reliability Engineers diagnose incidents, perform root "
        "cause analysis, and query SRE knowledge bases using Google Gemini.\n\n"
        "## Features\n"
        "- **Chat** – conversational interface backed by a RAG pipeline\n"
        "- **Incident Analysis** – LLM-assisted root cause identification\n"
        "- **RCA Report Generation** – structured post-mortem documents\n"
        "- **Knowledge Base** – ingest PDFs, URLs, runbooks, and more\n"
        "- **Observability** – Prometheus, Loki, and Grafana proxy queries\n"
    ),
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
    # OpenAPI / Swagger UI paths
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    contact={
        "name": "SRE Copilot Team",
        "email": "sre-copilot@example.com",
    },
    license_info={
        "name": "MIT",
        "url": "https://opensource.org/licenses/MIT",
    },
    openapi_tags=[
        {"name": "chat", "description": "Conversational RAG chat endpoints"},
        {"name": "ingest", "description": "Document ingestion and knowledge base management"},
        {"name": "incidents", "description": "AI-powered incident analysis"},
        {"name": "rca", "description": "Root cause analysis report generation"},
        {"name": "observability", "description": "Prometheus / Loki / Grafana proxy"},
        {"name": "health", "description": "Health and readiness probes"},
    ],
)

# ---------------------------------------------------------------------------
# Middleware (added in reverse call order: last-added = outermost wrapper)
# ---------------------------------------------------------------------------

# 1. CORS — must be the outermost middleware so preflight requests are handled
#    before auth and logging.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Process-Time"],
)

# 2. Request / response logging — logs all inbound requests and outbound responses.
app.add_middleware(LoggingMiddleware)

# 3. API key authentication — validates X-API-Key on protected routes.
app.add_middleware(APIKeyMiddleware)

# ---------------------------------------------------------------------------
# Prometheus metrics ASGI sub-application
# ---------------------------------------------------------------------------

# Mounted at /metrics — scraped by Prometheus.
# No auth middleware is applied here (it's a separate ASGI app mounted directly).
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)

# ---------------------------------------------------------------------------
# Route registration
# ---------------------------------------------------------------------------

# Health probes (no auth required — always public)
health_router = _import_router("app.api.routes.health")
app.include_router(health_router, prefix="/health", tags=["health"])

# Core API routers
chat_router = _import_router("app.api.routes.chat")
app.include_router(chat_router, prefix="/api/v1/chat", tags=["chat"])

ingest_router = _import_router("app.api.routes.ingestion")
app.include_router(ingest_router, prefix="/api/v1/ingest", tags=["ingest"])

incidents_router = _import_router("app.api.routes.incidents")
app.include_router(incidents_router, prefix="/api/v1/incidents", tags=["incidents"])

rca_router = _import_router("app.api.routes.rca")
app.include_router(rca_router, prefix="/api/v1/rca", tags=["rca"])

observability_router = _import_router("app.api.routes.observability")
app.include_router(
    observability_router,
    prefix="/api/v1/observability",
    tags=["observability"],
)

# ---------------------------------------------------------------------------
# Root endpoint
# ---------------------------------------------------------------------------


@app.get(
    "/",
    summary="Application info",
    response_description="Basic metadata about the running application",
    include_in_schema=True,
)
async def root() -> Dict[str, Any]:
    """
    Returns basic metadata about the SRE Copilot service.

    Useful as a quick sanity-check that the application is running.
    """
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": "AI-Powered SRE Copilot backend",
        "docs": "/docs",
        "health": "/health",
        "metrics": "/metrics",
        "api": {
            "chat": "/api/v1/chat",
            "ingest": "/api/v1/ingest",
            "incidents": "/api/v1/incidents",
            "rca": "/api/v1/rca",
            "observability": "/api/v1/observability",
        },
    }


# ---------------------------------------------------------------------------
# Global exception handler
# ---------------------------------------------------------------------------


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Catch-all handler for any unhandled exception that escapes a route handler.

    Logs the full traceback internally and returns a sanitised HTTP 500 JSON
    response to the client (no internal stack traces are leaked).
    """
    request_id: str = getattr(request.state, "request_id", "unknown")

    # Record the error in Prometheus
    ERROR_COUNT.labels(service="global", error_type=type(exc).__name__).inc()

    logger.error(
        "Unhandled exception — returning HTTP 500",
        request_id=request_id,
        path=request.url.path,
        method=request.method,
        exception_type=type(exc).__name__,
        exception_message=str(exc),
        traceback=traceback.format_exc(),
    )

    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal Server Error",
            "detail": (
                "An unexpected error occurred. Please check the server logs "
                f"for request_id={request_id}."
            ),
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )
