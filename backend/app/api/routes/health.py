"""
app/api/routes/health.py
------------------------
Health check, readiness, and liveness endpoints.

Endpoint summary
----------------
GET /health
    Aggregate health status. Returns 200 if all services are healthy,
    or 207 (Multi-Status) if one or more are degraded.

GET /health/ready
    Kubernetes *readiness* probe.  Returns 200 only when ChromaDB is
    reachable and the collection exists.  Returns 503 otherwise so that
    Kubernetes stops routing traffic to the pod.

GET /health/live
    Kubernetes *liveness* probe.  Always returns 200 as long as the
    Python process is alive and the event loop is responsive.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, Literal

import chromadb
from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)
settings = get_settings()

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

ServiceStatus = Literal["ok", "error"]


async def _check_chromadb() -> tuple[ServiceStatus, str]:
    """
    Attempt a heartbeat call to ChromaDB and verify the configured collection
    is accessible.

    Returns
    -------
    tuple[ServiceStatus, str]
        (``"ok"`` or ``"error"``, human-readable detail message)
    """
    try:
        client = chromadb.HttpClient(
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
        )
        # heartbeat() returns a nanosecond timestamp if the server is up
        ns = client.heartbeat()
        # Optionally verify the collection exists
        client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )
        return "ok", f"heartbeat={ns}"
    except Exception as exc:
        logger.warning(
            "ChromaDB health check failed",
            error=str(exc),
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
        )
        return "error", str(exc)


def _check_gemini() -> tuple[ServiceStatus, str]:
    """
    Verify that the ``GOOGLE_API_KEY`` setting is non-empty.

    A non-empty key is considered ``"ok"`` because making a live test call on
    every health check would be too expensive and rate-limited.

    Returns
    -------
    tuple[ServiceStatus, str]
        (``"ok"`` or ``"error"``, detail message)
    """
    if settings.GOOGLE_API_KEY:
        return "ok", f"model={settings.GEMINI_MODEL}"
    return "error", "GOOGLE_API_KEY is not set"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get(
    "",  # mounted at /health (prefix supplied by main.py)
    summary="Aggregate health check",
    response_description="Overall health status of the SRE Copilot service",
    tags=["health"],
)
async def health_check(response: Response) -> Dict[str, Any]:
    """
    Aggregate health endpoint that checks all downstream services.

    Returns HTTP **200** when all services are healthy, or **207** when at
    least one service is degraded so that monitoring dashboards can distinguish
    a full outage from partial degradation.

    Response body::

        {
          "status": "healthy" | "degraded",
          "version": "1.0.0",
          "timestamp": "2024-06-10T14:30:00Z",
          "services": {
            "chromadb": "ok" | "error",
            "gemini": "ok" | "error"
          },
          "details": {
            "chromadb": "<detail string>",
            "gemini": "<detail string>"
          }
        }
    """
    start = time.perf_counter()

    chroma_status, chroma_detail = await _check_chromadb()
    gemini_status, gemini_detail = _check_gemini()

    all_ok = chroma_status == "ok" and gemini_status == "ok"
    overall = "healthy" if all_ok else "degraded"

    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

    if not all_ok:
        # 207 Multi-Status signals partial degradation to monitoring tools
        response.status_code = status.HTTP_207_MULTI_STATUS

    return {
        "status": overall,
        "version": settings.APP_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "check_duration_ms": elapsed_ms,
        "services": {
            "chromadb": chroma_status,
            "gemini": gemini_status,
        },
        "details": {
            "chromadb": chroma_detail,
            "gemini": gemini_detail,
        },
    }


@router.get(
    "/ready",
    summary="Kubernetes readiness probe",
    response_description="Readiness status — 200 if ready, 503 if not",
    tags=["health"],
    responses={
        200: {"description": "Service is ready to accept traffic"},
        503: {"description": "Service is not ready — ChromaDB unavailable"},
    },
)
async def readiness_probe(response: Response) -> Dict[str, Any]:
    """
    Kubernetes readiness probe.

    Kubernetes will stop routing traffic to this pod if this endpoint returns
    a non-2xx status code.  We check ChromaDB because it is the critical
    dependency: without it the RAG pipeline cannot retrieve documents.

    Returns **200** when ChromaDB is reachable, **503** otherwise.
    """
    chroma_status, chroma_detail = await _check_chromadb()

    if chroma_status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        logger.warning(
            "Readiness probe failed",
            chromadb_status=chroma_status,
            chromadb_detail=chroma_detail,
        )
        return {
            "ready": False,
            "reason": "ChromaDB is not reachable",
            "detail": chroma_detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    return {
        "ready": True,
        "chromadb": chroma_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get(
    "/live",
    summary="Kubernetes liveness probe",
    response_description="Always 200 while the process is alive",
    tags=["health"],
)
async def liveness_probe() -> Dict[str, Any]:
    """
    Kubernetes liveness probe.

    Returns HTTP **200** as long as the FastAPI event loop is responsive.
    Kubernetes will restart the container if this endpoint stops responding,
    which indicates a deadlock or OOM situation.

    This probe deliberately performs **no** downstream service checks — those
    belong in the readiness probe.  A failed downstream service should cause
    traffic to be re-routed (readiness), not the container to be restarted
    (liveness).
    """
    return {
        "alive": True,
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
