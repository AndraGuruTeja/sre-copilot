from typing import List, Dict, Any
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.services.observability_service import ObservabilityService

router = APIRouter(tags=["Observability Integration"])

obs_service_instance = ObservabilityService()

def get_observability_service() -> ObservabilityService:
    return obs_service_instance

@router.get("/alerts", response_model=List[Dict[str, Any]])
async def get_alerts(service: ObservabilityService = Depends(get_observability_service)):
    """Get active alerts from Prometheus Alertmanager."""
    return await service.get_active_alerts()

class PromQueryRequest(BaseModel):
    query: str
    time: str = None

@router.post("/query", response_model=Dict[str, Any])
async def query_prometheus(
    request: PromQueryRequest,
    service: ObservabilityService = Depends(get_observability_service)
):
    """Execute a PromQL query against Prometheus."""
    return await service.query_prometheus(request.query, request.time)

@router.get("/logs", response_model=List[Dict[str, Any]])
async def query_logs(
    query: str,
    start: str,
    end: str,
    limit: int = 100,
    service: ObservabilityService = Depends(get_observability_service)
):
    """Query logs from Loki."""
    return await service.query_loki_logs(query, start, end, limit)

class MetricExplainRequest(BaseModel):
    metric_name: str
    metric_value: float
    labels: Dict[str, str]

@router.post("/explain/metric", response_model=Dict[str, str])
async def explain_metric(
    request: MetricExplainRequest,
    service: ObservabilityService = Depends(get_observability_service)
):
    """Use AI to explain what a specific metric value means."""
    explanation = await service.explain_metric(request.metric_name, request.metric_value, request.labels)
    return {"explanation": explanation}

class CorrelateRequest(BaseModel):
    alerts: List[Dict[str, Any]]
    logs: List[Dict[str, Any]]

@router.post("/correlate", response_model=Dict[str, str])
async def correlate_alerts_logs(
    request: CorrelateRequest,
    service: ObservabilityService = Depends(get_observability_service)
):
    """Use AI to correlate active alerts with recent logs and suggest root cause."""
    analysis = await service.correlate_alerts_with_logs(request.alerts, request.logs)
    return {"analysis": analysis}

@router.get("/dashboard/summary", response_model=Dict[str, Any])
async def get_dashboard_summary(service: ObservabilityService = Depends(get_observability_service)):
    """Get a quick summary of overall system health (mocked or aggregated data)."""
    alerts = await service.get_active_alerts()
    return {
        "status": "warning" if alerts else "healthy",
        "active_alerts_count": len(alerts),
        "components_checked": 5,
        "message": f"System has {len(alerts)} active alerts." if alerts else "All systems operational."
    }
