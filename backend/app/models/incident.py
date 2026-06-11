"""
app/models/incident.py
----------------------
Pydantic v2 models for incident analysis payloads.

These types are used by the ``/api/v1/incidents`` router and the
underlying LLM-based incident analysis service.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class Severity(str, Enum):
    """Incident severity levels following a typical on-call runbook convention."""

    CRITICAL = "critical"   # Production down / data loss risk
    HIGH = "high"           # Major feature unavailable
    MEDIUM = "medium"       # Degraded performance / partial outage
    LOW = "low"             # Minor issue / no user impact


class IncidentType(str, Enum):
    """Well-known incident categories that guide the LLM's analysis prompt."""

    POD_CRASH = "pod_crash"
    HIGH_CPU = "high_cpu"
    DISK_FULL = "disk_full"
    SERVICE_UNAVAILABLE = "service_unavailable"
    DB_CONNECTION = "db_connection"
    MEMORY_LEAK = "memory_leak"
    NETWORK_LATENCY = "network_latency"
    CUSTOM = "custom"


# ---------------------------------------------------------------------------
# Input model
# ---------------------------------------------------------------------------


class IncidentInput(BaseModel):
    """
    All evidence collected about an incident that is fed into the LLM
    analysis pipeline.
    """

    title: str = Field(
        ...,
        min_length=5,
        max_length=200,
        description="Short descriptive title of the incident.",
    )
    description: str = Field(
        ...,
        min_length=10,
        description="Detailed description of the observed problem.",
    )
    error_messages: List[str] = Field(
        default_factory=list,
        description="Raw error messages or exception strings collected from logs.",
    )
    k8s_events: Optional[str] = Field(
        default=None,
        description=(
            "Output of ``kubectl get events`` or similar Kubernetes event dump, "
            "pasted as a single string."
        ),
    )
    logs: Optional[str] = Field(
        default=None,
        description="Relevant log excerpts (tail of application / system logs).",
    )
    prometheus_alerts: Optional[List[str]] = Field(
        default=None,
        description="Firing Prometheus alert names or full alert JSON payloads.",
    )
    affected_services: List[str] = Field(
        default_factory=list,
        description="Microservice / component names impacted by the incident.",
    )
    severity: Severity = Field(
        ..., description="Caller-assessed severity of the incident."
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "title": "API Gateway returning 503 for all /checkout requests",
                    "description": "Users unable to complete purchases since 14:32 UTC.",
                    "error_messages": [
                        "upstream connect error or disconnect/reset before headers",
                        "no healthy upstream",
                    ],
                    "affected_services": ["api-gateway", "checkout-service"],
                    "severity": "critical",
                }
            ]
        }
    }


# ---------------------------------------------------------------------------
# Output sub-models
# ---------------------------------------------------------------------------


class RootCause(BaseModel):
    """
    A single hypothesised root cause ranked by the LLM's confidence.
    """

    description: str = Field(
        ..., description="Human-readable explanation of the potential root cause."
    )
    probability: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description=(
            "LLM-estimated probability (0–1) that this is the true root cause. "
            "All root causes in a list do NOT need to sum to 1."
        ),
    )
    evidence: str = Field(
        ...,
        description="Evidence from the provided logs / events that supports this hypothesis.",
    )
    investigation_steps: List[str] = Field(
        default_factory=list,
        description="Ordered checklist of commands / actions to confirm this root cause.",
    )


class RemediationAction(BaseModel):
    """
    A concrete action an engineer should take to resolve or mitigate the incident.
    """

    action: str = Field(
        ..., description="Clear, imperative description of the action to perform."
    )
    priority: int = Field(
        ...,
        ge=1,
        description="Execution order (1 = first). Lower numbers should be done first.",
    )
    estimated_time: str = Field(
        ...,
        description="Human-readable time estimate, e.g. '5 minutes', '< 1 hour'.",
    )
    risk_level: str = Field(
        ...,
        pattern="^(low|medium|high)$",
        description="Risk of applying this remediation: 'low', 'medium', or 'high'.",
    )
    command: Optional[str] = Field(
        default=None,
        description="Optional CLI command or kubectl/shell snippet to execute the action.",
    )


# ---------------------------------------------------------------------------
# Aggregate analysis result
# ---------------------------------------------------------------------------


class IncidentAnalysis(BaseModel):
    """
    Full structured output of the LLM-based incident analysis.

    ``root_causes`` is sorted by descending ``probability`` so that index 0
    is the most likely cause.
    ``remediation_actions`` is sorted by ascending ``priority``.
    """

    incident_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique identifier assigned to this analysis run.",
    )
    title: str = Field(..., description="Incident title (echoed from the input).")
    severity: Severity = Field(..., description="Severity level (echoed from input).")
    summary: str = Field(
        ..., description="2–4 sentence executive summary of the incident and findings."
    )
    root_causes: List[RootCause] = Field(
        ...,
        min_length=1,
        description="Ordered list of hypothesised root causes (highest probability first).",
    )
    remediation_actions: List[RemediationAction] = Field(
        ...,
        min_length=1,
        description="Ordered list of recommended actions (lowest priority number first).",
    )
    escalation_needed: bool = Field(
        ...,
        description=(
            "True if the LLM recommends escalating to an on-call engineer or "
            "a vendor support team."
        ),
    )
    similar_incidents: List[str] = Field(
        default_factory=list,
        description=(
            "Titles or IDs of previous incidents in the knowledge base that are "
            "similar to the current one."
        ),
    )
    analysed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when the analysis was generated.",
    )
