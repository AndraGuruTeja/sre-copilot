"""
app/core/metrics.py
-------------------
Prometheus instrumentation for the SRE Copilot backend.

All metric objects are module-level singletons.  Import them directly wherever
you need to record an observation:

    from app.core.metrics import REQUEST_COUNT, track_request_metrics

Metrics exposed
---------------
* REQUEST_COUNT          – total HTTP requests (method, endpoint, status_code)
* REQUEST_LATENCY        – HTTP request duration histogram (method, endpoint)
* RAG_RETRIEVAL_LATENCY  – duration of RAG retrieval calls
* LLM_RESPONSE_LATENCY   – duration of LLM generation calls
* LLM_TOKEN_USAGE        – LLM token counters (model, type = prompt|completion)
* ACTIVE_SESSIONS        – current number of active chat sessions (gauge)
* INGESTION_COUNT        – document ingestion events (doc_type, status)
* ERROR_COUNT            – application errors (service, error_type)
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from functools import wraps
from typing import Any, AsyncGenerator, Callable, Optional

from prometheus_client import Counter, Gauge, Histogram

# ---------------------------------------------------------------------------
# Metric definitions
# ---------------------------------------------------------------------------

# HTTP request metrics
REQUEST_COUNT: Counter = Counter(
    name="sre_copilot_http_requests_total",
    documentation="Total number of HTTP requests processed.",
    labelnames=["method", "endpoint", "status_code"],
)

REQUEST_LATENCY: Histogram = Histogram(
    name="sre_copilot_http_request_duration_seconds",
    documentation="HTTP request latency in seconds.",
    labelnames=["method", "endpoint"],
    buckets=(
        0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0,
    ),
)

# RAG pipeline metrics
RAG_RETRIEVAL_LATENCY: Histogram = Histogram(
    name="sre_copilot_rag_retrieval_duration_seconds",
    documentation="Latency of RAG document retrieval operations.",
    labelnames=["collection"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0),
)

# LLM metrics
LLM_RESPONSE_LATENCY: Histogram = Histogram(
    name="sre_copilot_llm_response_duration_seconds",
    documentation="Latency of LLM generation calls (first token to last token).",
    labelnames=["model"],
    buckets=(0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 120.0),
)

LLM_TOKEN_USAGE: Counter = Counter(
    name="sre_copilot_llm_tokens_total",
    documentation=(
        "Total LLM tokens consumed. "
        "Label 'type' is one of: prompt, completion."
    ),
    labelnames=["model", "type"],
)

# Session metrics
ACTIVE_SESSIONS: Gauge = Gauge(
    name="sre_copilot_active_sessions",
    documentation="Number of currently active chat sessions.",
)

# Document ingestion metrics
INGESTION_COUNT: Counter = Counter(
    name="sre_copilot_ingestion_total",
    documentation="Total document ingestion events.",
    labelnames=["doc_type", "status"],
)

# Error metrics
ERROR_COUNT: Counter = Counter(
    name="sre_copilot_errors_total",
    documentation="Total number of application errors.",
    labelnames=["service", "error_type"],
)


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------


@asynccontextmanager
async def track_request_metrics(
    method: str,
    endpoint: str,
) -> AsyncGenerator[None, None]:
    """
    Async context manager that records HTTP request count and latency.

    Usage (typically inside middleware)::

        async with track_request_metrics("GET", "/api/v1/chat"):
            response = await call_next(request)

    The *status_code* label defaults to ``"500"`` if the block raises; callers
    that know the final status code before exiting should use
    ``REQUEST_COUNT.labels(...)`` directly.

    Parameters
    ----------
    method:
        HTTP verb, e.g. ``"GET"``, ``"POST"``.
    endpoint:
        Normalised route path, e.g. ``"/api/v1/chat"``.
    """
    start = time.perf_counter()
    status_code = "500"
    try:
        yield
        status_code = "200"  # overridden by middleware after call_next
    except Exception:
        ERROR_COUNT.labels(service="http", error_type="unhandled_exception").inc()
        raise
    finally:
        duration = time.perf_counter() - start
        REQUEST_LATENCY.labels(method=method, endpoint=endpoint).observe(duration)
        REQUEST_COUNT.labels(
            method=method,
            endpoint=endpoint,
            status_code=status_code,
        ).inc()


def track_rag_latency(collection: str = "default") -> Any:
    """
    Decorator that measures RAG retrieval latency for a sync or async function.

    Usage::

        @track_rag_latency(collection="sre_knowledge_base")
        async def retrieve_docs(query: str) -> list[Document]:
            ...
    """
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        import asyncio

        if asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = time.perf_counter()
                try:
                    return await func(*args, **kwargs)
                finally:
                    RAG_RETRIEVAL_LATENCY.labels(collection=collection).observe(
                        time.perf_counter() - start
                    )
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = time.perf_counter()
                try:
                    return func(*args, **kwargs)
                finally:
                    RAG_RETRIEVAL_LATENCY.labels(collection=collection).observe(
                        time.perf_counter() - start
                    )
            return sync_wrapper

    return decorator


def track_llm_latency(model: str) -> Any:
    """
    Decorator that measures LLM generation latency for a sync or async function.

    Also records token usage if the wrapped function returns an object with
    ``usage_metadata`` (e.g. a ``langchain`` ``AIMessage``).

    Usage::

        @track_llm_latency(model="gemini-1.5-pro")
        async def generate_response(prompt: str) -> AIMessage:
            ...
    """
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        import asyncio

        if asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = time.perf_counter()
                try:
                    result = await func(*args, **kwargs)
                    _record_token_usage(result, model)
                    return result
                finally:
                    LLM_RESPONSE_LATENCY.labels(model=model).observe(
                        time.perf_counter() - start
                    )
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = time.perf_counter()
                try:
                    result = func(*args, **kwargs)
                    _record_token_usage(result, model)
                    return result
                finally:
                    LLM_RESPONSE_LATENCY.labels(model=model).observe(
                        time.perf_counter() - start
                    )
            return sync_wrapper

    return decorator


def _record_token_usage(result: Any, model: str) -> None:
    """
    Inspect *result* for token usage metadata and update Prometheus counters.

    Supports both the ``usage_metadata`` attribute pattern (LangChain AIMessage)
    and a plain ``usage`` dict pattern.
    """
    usage: Optional[Any] = None
    if hasattr(result, "usage_metadata"):
        usage = result.usage_metadata  # LangChain AIMessage
    elif hasattr(result, "usage"):
        usage = result.usage  # raw Gemini response

    if usage is None:
        return

    # Attribute names vary slightly between SDK versions; try both styles.
    prompt_tokens: int = (
        getattr(usage, "prompt_token_count", None)
        or getattr(usage, "input_tokens", None)
        or (usage.get("prompt_tokens", 0) if isinstance(usage, dict) else 0)
    )
    completion_tokens: int = (
        getattr(usage, "candidates_token_count", None)
        or getattr(usage, "output_tokens", None)
        or (usage.get("completion_tokens", 0) if isinstance(usage, dict) else 0)
    )

    if prompt_tokens:
        LLM_TOKEN_USAGE.labels(model=model, type="prompt").inc(prompt_tokens)
    if completion_tokens:
        LLM_TOKEN_USAGE.labels(model=model, type="completion").inc(completion_tokens)


def instrument_route(endpoint_override: Optional[str] = None) -> Any:
    """
    FastAPI route decorator that records ``REQUEST_COUNT`` and
    ``REQUEST_LATENCY`` for the decorated endpoint function.

    Unlike the middleware-based approach this works at the individual route
    level and is useful for granular per-handler metrics.

    Usage::

        @router.get("/analysis")
        @instrument_route(endpoint_override="/api/v1/incidents/analysis")
        async def analyse_incident(body: IncidentInput) -> IncidentAnalysis:
            ...

    Parameters
    ----------
    endpoint_override:
        If provided, used as the ``endpoint`` Prometheus label instead of the
        function name.  Useful for keeping label cardinality low.
    """
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        import asyncio

        label_endpoint = endpoint_override or f"/{func.__name__}"

        if asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = time.perf_counter()
                status_code = "500"
                try:
                    result = await func(*args, **kwargs)
                    status_code = "200"
                    return result
                except Exception:
                    ERROR_COUNT.labels(
                        service="route", error_type=func.__name__
                    ).inc()
                    raise
                finally:
                    duration = time.perf_counter() - start
                    REQUEST_LATENCY.labels(
                        method="POST", endpoint=label_endpoint
                    ).observe(duration)
                    REQUEST_COUNT.labels(
                        method="POST",
                        endpoint=label_endpoint,
                        status_code=status_code,
                    ).inc()
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = time.perf_counter()
                status_code = "500"
                try:
                    result = func(*args, **kwargs)
                    status_code = "200"
                    return result
                except Exception:
                    ERROR_COUNT.labels(
                        service="route", error_type=func.__name__
                    ).inc()
                    raise
                finally:
                    duration = time.perf_counter() - start
                    REQUEST_LATENCY.labels(
                        method="GET", endpoint=label_endpoint
                    ).observe(duration)
                    REQUEST_COUNT.labels(
                        method="GET",
                        endpoint=label_endpoint,
                        status_code=status_code,
                    ).inc()
            return sync_wrapper

    return decorator
