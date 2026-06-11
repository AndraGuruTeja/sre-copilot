import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.services.ingestion_service import IngestionService
from app.models.document import IngestionResponse, KnowledgeBaseStats, SearchResult
from app.api.routes.ingestion import get_ingestion_service

client = TestClient(app)

@pytest.fixture
def mock_ingestion_service():
    with patch("app.api.routes.ingestion.get_ingestion_service") as mock_get_service:
        mock_service = MagicMock(spec=IngestionService)
        
        mock_service.ingest_text.return_value = IngestionResponse(
            success=True, doc_id="doc-123", filename="test.txt", chunks_created=2, message="Success"
        )
        
        mock_service.get_stats.return_value = KnowledgeBaseStats(
            total_documents=1, total_chunks=2, categories={"other": 2}, last_updated=None
        )
        
        mock_service.search_documents.return_value = [
            SearchResult(doc_id="doc-123", content="Test context", source_file="test.txt", category="other", similarity_score=0.9, metadata={})
        ]
        
        mock_service.delete_document.return_value = True
        
        mock_get_service.return_value = mock_service
        app.dependency_overrides[get_ingestion_service] = lambda: mock_service
        yield mock_service
        app.dependency_overrides.pop(get_ingestion_service, None)

def test_ingest_text(mock_ingestion_service):
    response = client.post(
        "/api/v1/ingest/text",
        json={"text": "Some content", "filename": "test.txt", "category": "other", "tags": ["test"]}
    )
    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["doc_id"] == "doc-123"

def test_get_stats(mock_ingestion_service):
    response = client.get("/api/v1/ingest/stats")
    assert response.status_code == 200
    assert response.json()["total_chunks"] == 2

def test_search(mock_ingestion_service):
    response = client.post(
        "/api/v1/ingest/search",
        json={"query": "test query", "top_k": 5}
    )
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["doc_id"] == "doc-123"

def test_delete_document(mock_ingestion_service):
    response = client.delete("/api/v1/ingest/documents/doc-123")
    assert response.status_code == 200
    assert response.json()["status"] == "success"
