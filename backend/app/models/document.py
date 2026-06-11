"""
app/models/document.py
----------------------
Pydantic v2 models for document ingestion, knowledge-base management,
and semantic search payloads.

These types are consumed by the ``/api/v1/ingest`` router and the
underlying ChromaDB + LangChain ingestion pipeline.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, HttpUrl, field_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class DocCategory(str, Enum):
    """
    High-level category that describes the type of knowledge stored in a document.

    Used to partition the retrieval scope and to label ingestion metrics.
    """

    KUBERNETES = "kubernetes"
    LINUX = "linux"
    AWS = "aws"
    AZURE = "azure"
    GCP = "gcp"
    RUNBOOK = "runbook"
    INCIDENT_REPORT = "incident_report"
    RCA = "rca"
    SOP = "sop"                             # Standard Operating Procedure
    TROUBLESHOOTING_GUIDE = "troubleshooting_guide"
    OTHER = "other"


# ---------------------------------------------------------------------------
# Document metadata
# ---------------------------------------------------------------------------


class DocumentMetadata(BaseModel):
    """
    Persisted metadata for every document ingested into the knowledge base.

    Stored alongside the vector embeddings in ChromaDB as a JSON payload,
    and returned as part of search results so the frontend can provide
    proper citations.
    """

    doc_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Stable unique identifier (UUID) assigned to this document.",
    )
    filename: str = Field(
        ..., description="Original filename, e.g. 'k8s-runbook-v2.pdf'."
    )
    source_url: Optional[str] = Field(
        default=None,
        description="URL from which the document was fetched (if applicable).",
    )
    category: DocCategory = Field(
        ..., description="Document category used for retrieval scoping."
    )
    tags: List[str] = Field(
        default_factory=list,
        description="Free-form tags for additional filtering, e.g. ['oom', 'memory', 'java'].",
    )
    ingested_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when the document was ingested.",
    )
    chunk_count: Optional[int] = Field(
        default=None,
        ge=0,
        description="Number of text chunks the document was split into.",
    )
    file_size_bytes: Optional[int] = Field(
        default=None,
        ge=0,
        description="Size of the source file in bytes.",
    )


# ---------------------------------------------------------------------------
# Ingestion request / response
# ---------------------------------------------------------------------------


class IngestionRequest(BaseModel):
    """
    Payload for requesting the ingestion of a remote document via URL.

    For local file uploads the file is supplied as a multipart form field
    alongside this model's fields.
    """

    url: Optional[str] = Field(
        default=None,
        description=(
            "Public URL to fetch and ingest. "
            "Mutually exclusive with uploading a file directly."
        ),
    )
    category: DocCategory = Field(
        ..., description="Category to assign to the ingested document."
    )
    tags: List[str] = Field(
        default_factory=list,
        description="Optional list of tags for filtering and discovery.",
    )
    description: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Optional human-readable description stored in metadata.",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "url": "https://kubernetes.io/docs/concepts/workloads/pods/",
                    "category": "kubernetes",
                    "tags": ["pods", "workloads", "basics"],
                    "description": "Official Kubernetes pod concepts page",
                }
            ]
        }
    }


class IngestionResponse(BaseModel):
    """
    Result returned after an ingestion job completes (success or failure).
    """

    success: bool = Field(
        ..., description="True if the document was ingested without errors."
    )
    doc_id: str = Field(
        ..., description="Unique identifier assigned to the ingested document."
    )
    filename: str = Field(
        ..., description="Resolved filename used for the ingested document."
    )
    chunks_created: int = Field(
        ...,
        ge=0,
        description="Number of text chunks added to the vector store.",
    )
    message: str = Field(
        ..., description="Human-readable status message or error description."
    )


# ---------------------------------------------------------------------------
# Knowledge-base statistics
# ---------------------------------------------------------------------------


class KnowledgeBaseStats(BaseModel):
    """
    Aggregated statistics about the entire knowledge base returned by the
    ``GET /api/v1/ingest/stats`` endpoint.
    """

    total_documents: int = Field(
        ..., ge=0, description="Total number of unique source documents ingested."
    )
    total_chunks: int = Field(
        ..., ge=0, description="Total number of vector chunks in the collection."
    )
    categories: Dict[str, int] = Field(
        ...,
        description=(
            "Mapping of DocCategory value → document count, "
            "e.g. {'kubernetes': 12, 'runbook': 5}."
        ),
    )
    last_updated: Optional[datetime] = Field(
        default=None, description="UTC timestamp of the most recently ingested document."
    )


# ---------------------------------------------------------------------------
# Semantic search
# ---------------------------------------------------------------------------


class SearchRequest(BaseModel):
    """
    Request body for the ``POST /api/v1/ingest/search`` endpoint that allows
    direct semantic search over the knowledge base without going through the
    full chat pipeline.
    """

    query: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        description="Natural language query to search for in the knowledge base.",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=50,
        description="Number of results to return.",
    )
    categories: Optional[List[DocCategory]] = Field(
        default=None,
        description=(
            "Optional filter: only return chunks belonging to these categories. "
            "If None (default), search the entire collection."
        ),
    )
    min_similarity: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description=(
            "Minimum cosine similarity threshold (0.0 = no filter, "
            "1.0 = exact match only)."
        ),
    )


class SearchResult(BaseModel):
    """
    A single document chunk returned by a semantic search query.
    """

    doc_id: str = Field(
        ..., description="Identifier of the parent document this chunk belongs to."
    )
    content: str = Field(
        ..., description="Full text content of the retrieved chunk."
    )
    source_file: str = Field(
        ..., description="Original filename or URL of the parent document."
    )
    category: DocCategory = Field(
        ..., description="Category of the parent document."
    )
    similarity_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Cosine similarity score between the query and this chunk.",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Additional metadata fields stored alongside this chunk in ChromaDB, "
            "e.g. page number, ingestion date, tags."
        ),
    )
