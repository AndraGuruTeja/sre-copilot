"""
app/core/logging.py
-------------------
Structured JSON logging for the SRE Copilot backend.

Features
--------
* JSON-formatted log records (one object per line) that are easy to ingest
  into Loki / Elasticsearch / Cloud Logging.
* Each log entry contains: timestamp (ISO-8601), level, logger name, message,
  and any *extra* keyword-arguments passed to the logger call.
* Per-request correlation IDs are stored in a ``contextvars.ContextVar`` so
  that every log statement emitted inside a request handler automatically
  includes the request's unique ID without passing it explicitly.

Usage
-----
    from app.core.logging import setup_logging, get_logger, set_correlation_id

    # Call once at application startup:
    setup_logging("INFO")

    # In request middleware:
    set_correlation_id("abc-123")

    # In any module:
    logger = get_logger(__name__)
    logger.info("Processing chat request", session_id="xyz", user_query="pod crashed")
"""

from __future__ import annotations

import json
import logging
import sys
import traceback
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# ---------------------------------------------------------------------------
# Correlation-ID context variable
# ---------------------------------------------------------------------------

# Holds the correlation / request ID for the currently executing async task.
# Middleware should call set_correlation_id() at the start of each request.
_correlation_id_var: ContextVar[str] = ContextVar(
    "correlation_id", default=""
)


def set_correlation_id(correlation_id: str) -> None:
    """Set the correlation ID for the current async context (request scope)."""
    _correlation_id_var.set(correlation_id)


def get_correlation_id() -> str:
    """Return the correlation ID for the current async context, or empty string."""
    return _correlation_id_var.get()


def generate_correlation_id() -> str:
    """Generate a new UUID-based correlation ID."""
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# JSON Formatter
# ---------------------------------------------------------------------------


class JSONFormatter(logging.Formatter):
    """
    Custom log formatter that serialises each ``LogRecord`` to a single-line
    JSON object.

    Standard fields emitted for every record
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    * ``timestamp``  – ISO-8601 UTC timestamp with microsecond precision
    * ``level``      – upper-cased level name (INFO, WARNING, …)
    * ``name``       – logger name (usually ``__name__`` of the emitting module)
    * ``message``    – formatted log message
    * ``correlation_id`` – from ``ContextVar``; empty string if not set

    Extra fields
    ~~~~~~~~~~~~
    Any keyword arguments passed via ``extra={"key": "value"}`` (or via the
    ``structlog``-style ``logger.info("msg", key=value)`` adapter below) are
    merged into the top-level JSON object.

    Exception information
    ~~~~~~~~~~~~~~~~~~~~~
    When a record carries exception info the serialised ``exception`` field
    contains the formatted traceback string.
    """

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        # Base payload
        payload: Dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "name": record.name,
            "message": record.getMessage(),
            "correlation_id": get_correlation_id(),
        }

        # Merge extra fields injected via logger.info("...", extra={...})
        # Standard LogRecord attributes we do NOT want to bubble up as extras:
        _SKIP = frozenset(
            {
                "args",
                "created",
                "exc_info",
                "exc_text",
                "filename",
                "funcName",
                "levelname",
                "levelno",
                "lineno",
                "message",
                "module",
                "msecs",
                "msg",
                "name",
                "pathname",
                "process",
                "processName",
                "relativeCreated",
                "stack_info",
                "taskName",
                "thread",
                "threadName",
            }
        )
        for key, value in record.__dict__.items():
            if key not in _SKIP:
                payload[key] = value

        # Exception details
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        elif record.exc_text:
            payload["exception"] = record.exc_text

        # Stack info (Python 3.5+)
        if record.stack_info:
            payload["stack_info"] = self.formatStack(record.stack_info)

        try:
            return json.dumps(payload, default=str, ensure_ascii=False)
        except (TypeError, ValueError):
            # Fallback: best-effort serialisation
            payload["_serialisation_error"] = True
            return json.dumps(
                {k: str(v) for k, v in payload.items()}, ensure_ascii=False
            )


# ---------------------------------------------------------------------------
# Keyword-argument logger adapter
# ---------------------------------------------------------------------------


class KWLoggerAdapter(logging.LoggerAdapter):
    """
    Thin adapter that allows callers to pass arbitrary keyword arguments
    which are forwarded to the underlying ``LogRecord`` via the ``extra`` dict.

    Example::

        logger = get_logger(__name__)
        logger.info("Pod restarted", pod="my-app-7d9f", namespace="production")
    """

    def process(
        self, msg: str, kwargs: Dict[str, Any]
    ) -> tuple[str, Dict[str, Any]]:
        # Keyword arguments that are NOT standard logger.info() params become
        # extra fields on the log record.
        standard_kwargs = {"exc_info", "stack_info", "stacklevel", "extra"}
        extra: Dict[str, Any] = dict(self.extra or {})

        # Pop any non-standard kwargs and add them to extra
        for key in list(kwargs.keys()):
            if key not in standard_kwargs:
                extra[key] = kwargs.pop(key)

        # Merge with any existing 'extra' already in kwargs
        existing_extra = kwargs.get("extra", {})
        extra.update(existing_extra)
        kwargs["extra"] = extra

        return msg, kwargs


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def setup_logging(log_level: str = "INFO") -> None:
    """
    Configure the root logger to emit JSON records to *stdout*.

    This function is idempotent — calling it multiple times with the same level
    is safe (duplicate handlers are avoided).

    Parameters
    ----------
    log_level:
        A standard Python logging level name:
        ``"DEBUG"``, ``"INFO"``, ``"WARNING"``, ``"ERROR"``, or ``"CRITICAL"``.
    """
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    root_logger = logging.getLogger()

    # Avoid adding duplicate handlers if called more than once
    if root_logger.handlers:
        for handler in root_logger.handlers:
            root_logger.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    handler.setLevel(numeric_level)

    root_logger.addHandler(handler)
    root_logger.setLevel(numeric_level)

    # Quieten noisy third-party libraries
    for noisy_lib in (
        "uvicorn.access",
        "chromadb",
        "httpx",
        "httpcore",
    ):
        logging.getLogger(noisy_lib).setLevel(logging.WARNING)

    root_logger.info(
        "Logging initialised",
        extra={"log_level": log_level},
    )


def get_logger(name: Optional[str] = None) -> KWLoggerAdapter:
    """
    Return a :class:`KWLoggerAdapter`-wrapped logger for *name*.

    Parameters
    ----------
    name:
        Typically ``__name__`` of the calling module. If omitted the root
        logger is wrapped.

    Returns
    -------
    KWLoggerAdapter
        A logger that supports keyword-argument extra fields::

            logger = get_logger(__name__)
            logger.warning("High memory usage", pod="api-server", usage_pct=92.4)
    """
    underlying = logging.getLogger(name)
    return KWLoggerAdapter(underlying, extra={})
