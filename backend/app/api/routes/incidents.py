from typing import List, Dict
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.models.incident import IncidentInput, IncidentAnalysis, IncidentType
from app.services.incident_service import IncidentService
from app.services.k8s_service import K8sService
from app.services.linux_service import LinuxService
from app.services.cloud_service import CloudService

router = APIRouter(tags=["Incident Management"])

incident_service = IncidentService()
k8s_service = K8sService()
linux_service = LinuxService()
cloud_service = CloudService()

def get_incident_service() -> IncidentService:
    return incident_service

def get_k8s_service() -> K8sService:
    return k8s_service

def get_linux_service() -> LinuxService:
    return linux_service

def get_cloud_service() -> CloudService:
    return cloud_service

@router.post("/analyze", response_model=IncidentAnalysis)
async def analyze_incident(
    request: IncidentInput, 
    service: IncidentService = Depends(get_incident_service)
):
    """Analyze a new incident and generate structured root cause probabilities and remediation steps."""
    return await service.analyze_incident(request)

@router.get("/types", response_model=List[Dict[str, str]])
def get_incident_types():
    """Get list of supported incident types for the UI dropdowns."""
    return [{"id": t.name, "name": t.value} for t in IncidentType]

class K8sTroubleshootRequest(BaseModel):
    issue_description: str
    namespace: str = "default"
    resource_name: str = ""
    error_output: str = ""
    k8s_events: str = ""

@router.post("/kubernetes", response_model=dict)
async def troubleshoot_kubernetes(
    request: K8sTroubleshootRequest,
    service: K8sService = Depends(get_k8s_service)
):
    """Specialized endpoint for Kubernetes troubleshooting."""
    return await service.troubleshoot(
        issue_description=request.issue_description,
        namespace=request.namespace,
        resource_name=request.resource_name,
        error_output=request.error_output,
        k8s_events=request.k8s_events
    )

class LinuxTroubleshootRequest(BaseModel):
    issue_type: str
    symptoms: str
    system_info: str = ""

@router.post("/linux", response_model=dict)
async def troubleshoot_linux(
    request: LinuxTroubleshootRequest,
    service: LinuxService = Depends(get_linux_service)
):
    """Specialized endpoint for Linux system troubleshooting."""
    return await service.troubleshoot(
        issue_type=request.issue_type,
        symptoms=request.symptoms,
        system_info=request.system_info
    )

class CloudTroubleshootRequest(BaseModel):
    cloud_provider: str
    service: str
    issue: str
    error_message: str = ""

@router.post("/cloud", response_model=dict)
async def troubleshoot_cloud(
    request: CloudTroubleshootRequest,
    service: CloudService = Depends(get_cloud_service)
):
    """Specialized endpoint for Cloud infrastructure troubleshooting."""
    return await service.troubleshoot(
        cloud_provider=request.cloud_provider,
        service=request.service,
        issue=request.issue,
        error_message=request.error_message
    )

@router.get("/playbook/{incident_type}", response_model=List[str])
def get_playbook(
    incident_type: str,
    service: IncidentService = Depends(get_incident_service)
):
    """Get standard remediation playbook steps for a known incident type."""
    try:
        enum_val = IncidentType[incident_type.upper()]
        return service.generate_runbook_steps(enum_val)
    except KeyError:
        raise HTTPException(status_code=400, detail=f"Unknown incident type: {incident_type}")
