"""
app/models/rca.py
-----------------
Pydantic v2 models for Post-Incident Review / Root Cause Analysis (RCA) reports.

The RCARequest captures all structured inputs the user provides (incident facts,
timeline, contributing factors) and RCAReport is the complete generated output
including the full Markdown document.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Timeline event helper
# ---------------------------------------------------------------------------


class TimelineEvent(BaseModel):
    """A single entry in the incident chronology."""

    time: str = Field(
        ...,
        description=(
            "ISO-8601 timestamp string or human-readable time such as "
            "'2024-06-10T14:32:00Z' or '14:32 UTC'."
        ),
    )
    event: str = Field(
        ...,
        min_length=3,
        description="Description of what happened at this point in time.",
    )
    actor: str = Field(
        ...,
        description=(
            "Who or what caused / observed this event, e.g. 'Prometheus alert', "
            "'on-call engineer', 'automated rollback'."
        ),
    )


# ---------------------------------------------------------------------------
# Corrective and preventive action helpers
# ---------------------------------------------------------------------------


class CorrectiveAction(BaseModel):
    """A tracked action item to fix the immediate problem."""

    action: str = Field(..., description="Description of the corrective action.")
    owner: str = Field(..., description="Team or individual responsible.")
    due_date: str = Field(
        ...,
        description="Target completion date, e.g. '2024-06-17' or '2 weeks'.",
    )
    priority: str = Field(
        ...,
        pattern="^(P1|P2|P3|P4|low|medium|high|critical)$",
        description="Priority label for the action item.",
    )


class PreventiveAction(BaseModel):
    """A longer-term action to prevent recurrence."""

    action: str = Field(..., description="Description of the preventive measure.")
    owner: str = Field(..., description="Team or individual responsible.")
    due_date: str = Field(
        ..., description="Target completion date or time-frame."
    )
    category: str = Field(
        default="process",
        description=(
            "Improvement category: 'monitoring', 'process', 'infrastructure', "
            "'documentation', 'testing', etc."
        ),
    )


# ---------------------------------------------------------------------------
# Request model (user inputs)
# ---------------------------------------------------------------------------


class RCARequest(BaseModel):
    """
    All information provided by the user to generate an RCA report.
    The LLM uses these fields to produce a thorough post-mortem document.
    """

    incident_id: Optional[str] = Field(
        default=None,
        description=(
            "Optional reference to an existing incident record or ticket number "
            "(e.g. 'INC-4521', Jira ID)."
        ),
    )
    title: str = Field(
        ...,
        min_length=5,
        max_length=250,
        description="Concise title of the incident (used as the report heading).",
    )
    incident_date: str = Field(
        ...,
        description=(
            "Date/time when the incident started, in ISO-8601 format or "
            "human-readable string."
        ),
    )
    incident_duration_minutes: int = Field(
        ...,
        ge=1,
        description="Total duration of the incident in minutes (from detection to resolution).",
    )
    affected_systems: List[str] = Field(
        ...,
        min_length=1,
        description="List of services, APIs, databases, or infrastructure components impacted.",
    )
    severity: str = Field(
        ...,
        description="Incident severity label, e.g. 'SEV-1', 'P1', 'critical'.",
    )
    incident_description: str = Field(
        ...,
        min_length=20,
        description=(
            "Detailed narrative of the incident: what failed, how it was detected, "
            "and how it was resolved."
        ),
    )
    timeline_events: List[TimelineEvent] = Field(
        ...,
        min_length=1,
        description="Ordered list of significant events during the incident.",
    )
    root_cause_summary: str = Field(
        ...,
        min_length=10,
        description=(
            "Engineer's summary of the agreed root cause.  "
            "The LLM will elaborate on this in the generated report."
        ),
    )
    contributing_factors: List[str] = Field(
        default_factory=list,
        description=(
            "Secondary factors that made the incident worse or harder to detect, "
            "e.g. 'missing alert thresholds', 'manual deployment process'."
        ),
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "title": "Database Connection Pool Exhaustion – 2024-06-10",
                    "incident_date": "2024-06-10T14:30:00Z",
                    "incident_duration_minutes": 47,
                    "affected_systems": ["api-gateway", "order-service", "postgres-primary"],
                    "severity": "SEV-1",
                    "incident_description": "Orders API returned 503 errors…",
                    "timeline_events": [
                        {
                            "time": "14:30",
                            "event": "Prometheus alert 'HighErrorRate' fired",
                            "actor": "Prometheus",
                        }
                    ],
                    "root_cause_summary": "Connection pool size insufficient for traffic spike.",
                    "contributing_factors": [
                        "No auto-scaling policy for DB connection pool",
                        "Slow-query not caught in staging load tests",
                    ],
                }
            ]
        }
    }


# ---------------------------------------------------------------------------
# Report sub-model
# ---------------------------------------------------------------------------


class RCASection(BaseModel):
    """A named section within the RCA report (used for structured rendering)."""

    title: str = Field(..., description="Section heading.")
    content: str = Field(..., description="Full text content of the section (Markdown).")


# ---------------------------------------------------------------------------
# Report output model
# ---------------------------------------------------------------------------


class RCAReport(BaseModel):
    """
    The complete generated Post-Incident Review / RCA report.

    All structured fields are also serialised into ``full_markdown`` for
    convenient download or copy-paste.
    """

    report_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique identifier for this report.",
    )
    title: str = Field(..., description="Report title (from the request).")
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when the report was generated.",
    )
    severity: str = Field(..., description="Incident severity label.")

    # ---- Structured sections -----------------------------------------------

    executive_summary: str = Field(
        ...,
        description=(
            "2–5 sentence summary suitable for leadership / stakeholders who "
            "do not need the full technical details."
        ),
    )
    impact_assessment: str = Field(
        ...,
        description=(
            "Quantified impact: affected user count, error rate, revenue impact, "
            "SLA breach details, etc."
        ),
    )
    timeline: List[TimelineEvent] = Field(
        ..., description="Expanded timeline with LLM-added context annotations."
    )
    root_cause_analysis: str = Field(
        ...,
        description="In-depth root cause analysis section (Markdown).",
    )
    contributing_factors: List[str] = Field(
        ...,
        description="Contributing factors with LLM-added explanation for each.",
    )
    corrective_actions: List[CorrectiveAction] = Field(
        ...,
        description="Tracked corrective actions to fix the root cause.",
    )
    preventive_actions: List[PreventiveAction] = Field(
        default_factory=list,
        description="Long-term preventive measures to avoid recurrence.",
    )
    lessons_learned: str = Field(
        ...,
        description=(
            "Key takeaways and lessons for the team (Markdown), covering process, "
            "tooling, and culture observations."
        ),
    )

    # ---- Full document ---------------------------------------------------------

    full_markdown: str = Field(
        ...,
        description=(
            "Complete RCA document rendered as a Markdown string, ready to be "
            "saved to Confluence, GitHub, or a shared drive."
        ),
    )
