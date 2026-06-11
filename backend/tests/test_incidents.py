import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.services.incident_service import IncidentService
from app.models.incident import IncidentAnalysis, IncidentType

client = TestClient(app)

from app.api.routes.incidents import get_incident_service, get_k8s_service

@pytest.fixture
def mock_incident_service():
    with patch("app.api.routes.incidents.get_incident_service") as mock_get_service:
        mock_service = MagicMock(spec=IncidentService)
        
        mock_analysis = IncidentAnalysis(
            incident_id="inc-123",
            title="Pod Crash",
            severity="high",
            summary="Test summary",
            root_causes=[{"description": "OOM", "probability": 0.9, "evidence": "logs", "investigation_steps": []}],
            remediation_actions=[
                {
                    "action": "Restart the failing pod",
                    "priority": 1,
                    "estimated_time": "5 minutes",
                    "risk_level": "low",
                    "command": "kubectl rollout restart deployment/api"
                }
            ],
            escalation_needed=False,
            similar_incidents=[]
        )
        mock_service.analyze_incident = AsyncMock(return_value=mock_analysis)
        mock_service.generate_runbook_steps.return_value = ["Step 1", "Step 2"]
        
        mock_get_service.return_value = mock_service
        app.dependency_overrides[get_incident_service] = lambda: mock_service
        yield mock_service
        app.dependency_overrides.pop(get_incident_service, None)

@pytest.fixture
def mock_k8s_service():
    with patch("app.api.routes.incidents.get_k8s_service") as mock_get_service:
        mock_service = MagicMock()
        mock_service.troubleshoot = AsyncMock(return_value={"analysis": "K8s analysis"})
        mock_get_service.return_value = mock_service
        app.dependency_overrides[get_k8s_service] = lambda: mock_service
        yield mock_service
        app.dependency_overrides.pop(get_k8s_service, None)

@pytest.mark.asyncio
async def test_analyze_incident(mock_incident_service):
    response = client.post(
        "/api/v1/incidents/analyze",
        json={
            "title": "Pod Crash",
            "description": "Pod keeps crashing",
            "severity": "HIGH",
            "affected_services": ["api"]
        }
    )
    assert response.status_code == 200
    assert response.json()["incident_id"] == "inc-123"

def test_get_incident_types():
    response = client.get("/api/v1/incidents/types")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert len(response.json()) > 0

@pytest.mark.asyncio
async def test_kubernetes_troubleshoot(mock_k8s_service):
    response = client.post(
        "/api/v1/incidents/kubernetes",
        json={"issue_description": "Pod crashing", "namespace": "default"}
    )
    assert response.status_code == 200
    assert response.json()["analysis"] == "K8s analysis"

def test_get_playbook(mock_incident_service):
    response = client.get("/api/v1/incidents/playbook/POD_CRASH")
    assert response.status_code == 200
    assert response.json() == ["Step 1", "Step 2"]
