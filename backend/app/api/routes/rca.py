from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse, Response

from app.models.rca import RCARequest, RCAReport
from app.services.rca_service import RCAService

router = APIRouter(tags=["Root Cause Analysis"])

rca_service_instance = RCAService()
# In-memory store for generated reports (would use a DB in real life)
generated_reports = {}

def get_rca_service() -> RCAService:
    return rca_service_instance

@router.post("/generate", response_model=RCAReport)
async def generate_rca(
    request: RCARequest, 
    service: RCAService = Depends(get_rca_service)
):
    """Generate a full Root Cause Analysis (RCA) document."""
    report = await service.generate_rca(request)
    generated_reports[report.report_id] = report
    return report

@router.get("/{report_id}/markdown", response_class=PlainTextResponse)
def get_rca_markdown(report_id: str, service: RCAService = Depends(get_rca_service)):
    """Get the raw markdown text of a generated RCA report."""
    if report_id not in generated_reports:
        raise HTTPException(status_code=404, detail="Report not found")
        
    report = generated_reports[report_id]
    return service.format_as_markdown(report)

@router.get("/{report_id}/download")
def download_rca(report_id: str, service: RCAService = Depends(get_rca_service)):
    """Download the RCA report as a markdown file."""
    if report_id not in generated_reports:
        raise HTTPException(status_code=404, detail="Report not found")
        
    report = generated_reports[report_id]
    content = service.format_as_markdown(report)
    
    filename = f"RCA_{report.title.replace(' ', '_')}_{report.generated_at.strftime('%Y%m%d')}.md"
    
    return Response(
        content=content,
        media_type="text/markdown",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
