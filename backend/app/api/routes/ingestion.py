from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel

from app.models.document import IngestionResponse, KnowledgeBaseStats, SearchRequest, SearchResult, DocCategory
from app.services.ingestion_service import IngestionService

router = APIRouter(tags=["Knowledge Base Ingestion"])

# Singleton service for DI
ingestion_service_instance = IngestionService()

def get_ingestion_service() -> IngestionService:
    return ingestion_service_instance

@router.post("/file", response_model=IngestionResponse)
async def ingest_file(
    file: UploadFile = File(...),
    category: str = Form("OTHER"),
    tags: str = Form(""),
    service: IngestionService = Depends(get_ingestion_service)
):
    """Upload and ingest a file (.md, .txt, .pdf, .json)."""
    # 50MB limit check would ideally be in middleware, but basic check here:
    file_bytes = await file.read()
    if len(file_bytes) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large. Maximum size is 50MB.")
        
    tag_list = [t.strip() for t in tags.split(",")] if tags else []
    return await service.ingest_file(file_bytes, file.filename, category, tag_list)

class UrlIngestRequest(BaseModel):
    url: str
    category: DocCategory = DocCategory.OTHER
    tags: List[str] = []

@router.post("/url", response_model=IngestionResponse)
async def ingest_url(request: UrlIngestRequest, service: IngestionService = Depends(get_ingestion_service)):
    """Ingest content from a URL."""
    return await service.ingest_url(request.url, request.category.value, request.tags)

class TextIngestRequest(BaseModel):
    text: str
    filename: str
    category: DocCategory = DocCategory.OTHER
    tags: List[str] = []

@router.post("/text", response_model=IngestionResponse)
def ingest_text(request: TextIngestRequest, service: IngestionService = Depends(get_ingestion_service)):
    """Ingest raw text."""
    return service.ingest_text(request.text, request.filename, request.category.value, request.tags)

@router.get("/stats", response_model=KnowledgeBaseStats)
def get_stats(service: IngestionService = Depends(get_ingestion_service)):
    """Get statistics about the vector knowledge base."""
    return service.get_stats()

@router.post("/search", response_model=List[SearchResult])
def search_kb(request: SearchRequest, service: IngestionService = Depends(get_ingestion_service)):
    """Perform a semantic search against the knowledge base."""
    return service.search_documents(request)

@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str, service: IngestionService = Depends(get_ingestion_service)):
    """Delete a document by ID."""
    success = service.delete_document(doc_id)
    if success:
        return {"status": "success", "message": f"Document {doc_id} deleted."}
    raise HTTPException(status_code=404, detail="Document not found or could not be deleted.")
