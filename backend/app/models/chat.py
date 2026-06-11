"""
app/models/chat.py
------------------
Pydantic v2 models for the chat API.

These models validate all request/response payloads for the
``/api/v1/chat`` router and serve as the single source of truth for
the chat contract between the frontend and the LLM pipeline.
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


class Role(str, Enum):
    """Participants in a chat conversation."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ContextType(str, Enum):
    """
    Domain hint that steers the RAG retriever towards the most relevant
    slice of the knowledge base.
    """

    GENERAL = "general"
    KUBERNETES = "kubernetes"
    LINUX = "linux"
    CLOUD = "cloud"
    INCIDENT = "incident"


# ---------------------------------------------------------------------------
# Core message / citation models
# ---------------------------------------------------------------------------


class SourceCitation(BaseModel):
    """
    A reference to a document chunk that was retrieved from the vector store
    and used (or available) to ground the LLM's answer.
    """

    document_id: str = Field(
        ...,
        description="Unique identifier for the source document chunk in ChromaDB.",
    )
    content_snippet: str = Field(
        ...,
        max_length=500,
        description="Truncated excerpt from the retrieved chunk (up to 500 chars).",
    )
    source_file: str = Field(
        ..., description="Original filename or URL of the source document."
    )
    page_number: Optional[int] = Field(
        default=None,
        ge=1,
        description="Page number within the source document (PDF only).",
    )
    similarity_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Cosine similarity score between the query and this chunk.",
    )


class ChatMessage(BaseModel):
    """
    A single turn in a conversation, attributed to a specific role.
    """

    role: Role = Field(..., description="The participant that produced this message.")
    content: str = Field(
        ...,
        min_length=1,
        description="Text content of the message.",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when the message was created.",
    )
    sources: Optional[List[SourceCitation]] = Field(
        default=None,
        description=(
            "Source citations grounding the assistant's reply. "
            "Only present on ASSISTANT messages."
        ),
    )


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    """
    Payload sent by the client to initiate or continue a chat session.
    """

    message: str = Field(
        ...,
        min_length=1,
        max_length=8192,
        description="The user's message / question.",
    )
    session_id: Optional[str] = Field(
        default=None,
        description=(
            "Existing session UUID to continue a conversation. "
            "Omit or send null to start a new session."
        ),
    )
    stream: bool = Field(
        default=True,
        description="If True, the response is streamed as SSE events.",
    )
    context_type: Optional[ContextType] = Field(
        default=None,
        description=(
            "Optional domain hint to filter the RAG retrieval scope. "
            "When omitted the retriever searches the entire knowledge base."
        ),
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "message": "Why is my Kubernetes pod stuck in CrashLoopBackOff?",
                    "session_id": None,
                    "stream": True,
                    "context_type": "kubernetes",
                }
            ]
        }
    }


class ChatResponse(BaseModel):
    """
    Response returned after a non-streaming chat completion.
    For streaming responses individual SSE events carry partial text.
    """

    message: str = Field(..., description="The full assistant reply text.")
    session_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Session UUID (newly created or carried from the request).",
    )
    sources: List[SourceCitation] = Field(
        default_factory=list,
        description="Document chunks used to ground the response.",
    )
    tokens_used: Optional[int] = Field(
        default=None,
        ge=0,
        description="Total tokens consumed by this request (prompt + completion).",
    )
    model: str = Field(
        ..., description="The Gemini model identifier used for this response."
    )


# ---------------------------------------------------------------------------
# Session management models
# ---------------------------------------------------------------------------


class SessionInfo(BaseModel):
    """
    Metadata about an active or historical chat session.
    """

    session_id: str = Field(..., description="Unique session UUID.")
    created_at: datetime = Field(
        ..., description="UTC timestamp when the session was first created."
    )
    message_count: int = Field(
        ..., ge=0, description="Total number of messages (both roles) in the session."
    )
    last_active: datetime = Field(
        ...,
        description="UTC timestamp of the most recent message in the session.",
    )
