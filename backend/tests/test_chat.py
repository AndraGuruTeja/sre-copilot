import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.services.chat_service import ChatService
from app.models.chat import ChatResponse

client = TestClient(app)

from app.api.routes.chat import get_shared_chat_service

@pytest.fixture
def mock_chat_service():
    with patch("app.api.routes.chat.get_shared_chat_service") as mock_get_service:
        mock_service = MagicMock(spec=ChatService)
        
        # Mock create_session
        mock_service.create_session.return_value = "test-session-123"
        
        # Mock get_response
        mock_response = ChatResponse(
            message="Test response",
            session_id="test-session-123",
            sources=[],
            model="gemini-1.5-pro"
        )
        mock_service.get_response = AsyncMock(return_value=mock_response)
        
        # Mock get_session_history
        mock_service.get_session_history.return_value = []
        
        # Mock list_sessions
        from datetime import datetime, timezone
        from app.models.chat import SessionInfo
        mock_service.list_sessions.return_value = [
            SessionInfo(
                session_id="test-session-123",
                created_at=datetime.now(timezone.utc),
                message_count=0,
                last_active=datetime.now(timezone.utc)
            )
        ]
        
        # Mock clear_session
        mock_service.clear_session.return_value = True
        
        mock_get_service.return_value = mock_service
        app.dependency_overrides[get_shared_chat_service] = lambda: mock_service
        yield mock_service
        app.dependency_overrides.pop(get_shared_chat_service, None)

def test_health_check():
    # If ChromaDB isn't running, this might return 207 instead of 200, but the endpoint exists.
    # We will mock the chromadb client or just check if it returns 200/207
    response = client.get("/health")
    assert response.status_code in [200, 207]
    assert "status" in response.json()

def test_create_session(mock_chat_service):
    response = client.post("/api/v1/chat/sessions")
    assert response.status_code == 200
    assert response.json() == {"session_id": "test-session-123"}
    mock_chat_service.create_session.assert_called_once()

@pytest.mark.asyncio
async def test_chat_response(mock_chat_service):
    response = client.post(
        "/api/v1/chat",
        json={"message": "Hello", "session_id": "test-session-123", "context_type": "general"}
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Test response"
    assert response.json()["session_id"] == "test-session-123"

def test_session_history(mock_chat_service):
    response = client.get("/api/v1/chat/sessions/test-session-123")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_clear_session(mock_chat_service):
    response = client.delete("/api/v1/chat/sessions/test-session-123")
    assert response.status_code == 200
    assert response.json()["status"] == "success"
