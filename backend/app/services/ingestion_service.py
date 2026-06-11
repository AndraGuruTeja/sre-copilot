import os
import tempfile
import uuid
from typing import List
import structlog
from app.rag.document_processor import DocumentProcessor
from app.rag.embeddings import GeminiEmbeddings
from app.rag.vectorstore import ChromaVectorStore
from app.models.document import IngestionResponse, KnowledgeBaseStats, SearchRequest, SearchResult

logger = structlog.get_logger(__name__)

class IngestionService:
    def __init__(self):
        self.processor = DocumentProcessor()
        self.embeddings = GeminiEmbeddings()
        self.vectorstore = ChromaVectorStore()

    async def ingest_file(self, file_content: bytes, filename: str, category: str, tags: List[str]) -> IngestionResponse:
        logger.info("Ingesting file", filename=filename, category=category)
        
        # Create a temp file to let DocumentProcessor read it
        suffix = os.path.splitext(filename)[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(file_content)
            temp_path = temp_file.name

        try:
            metadata = {
                "source_file": filename,
                "category": category,
                "tags": ",".join(tags) if tags else "",
                "doc_id": str(uuid.uuid4())
            }
            
            # 1. Process and Chunk
            chunks = self.processor.process_file(temp_path, metadata)
            if not chunks:
                return IngestionResponse(success=False, message="No content extracted from file.")
                
            # 2. Embed
            texts = [chunk.page_content for chunk in chunks]
            metadatas = [chunk.metadata for chunk in chunks]
            embeddings_list = self.embeddings.embed_documents(texts)
            
            # 3. Store
            self.vectorstore.add_documents(texts, embeddings_list, metadatas)
            
            return IngestionResponse(
                success=True, 
                doc_id=metadata["doc_id"], 
                filename=filename, 
                chunks_created=len(chunks), 
                message="Successfully ingested file."
            )
        except Exception as e:
            logger.error("Failed to ingest file", filename=filename, error=str(e))
            return IngestionResponse(success=False, message=str(e))
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    async def ingest_url(self, url: str, category: str, tags: List[str]) -> IngestionResponse:
        logger.info("Ingesting URL", url=url, category=category)
        try:
            metadata = {
                "source_file": url,
                "category": category,
                "tags": ",".join(tags) if tags else "",
                "doc_id": str(uuid.uuid4())
            }
            
            chunks = await self.processor.process_url(url, metadata)
            if not chunks:
                return IngestionResponse(success=False, message="No content extracted from URL.")
                
            texts = [chunk.page_content for chunk in chunks]
            metadatas = [chunk.metadata for chunk in chunks]
            embeddings_list = self.embeddings.embed_documents(texts)
            
            self.vectorstore.add_documents(texts, embeddings_list, metadatas)
            
            return IngestionResponse(
                success=True, 
                doc_id=metadata["doc_id"], 
                filename=url, 
                chunks_created=len(chunks), 
                message="Successfully ingested URL."
            )
        except Exception as e:
            logger.error("Failed to ingest URL", url=url, error=str(e))
            return IngestionResponse(success=False, message=str(e))

    def ingest_text(self, text: str, filename: str, category: str, tags: List[str]) -> IngestionResponse:
        logger.info("Ingesting text", filename=filename)
        try:
            metadata = {
                "source_file": filename,
                "category": category,
                "tags": ",".join(tags) if tags else "",
                "doc_id": str(uuid.uuid4())
            }
            
            chunks = self.processor.process_text(text, metadata)
            if not chunks:
                return IngestionResponse(success=False, message="No content to ingest.")
                
            texts = [chunk.page_content for chunk in chunks]
            metadatas = [chunk.metadata for chunk in chunks]
            embeddings_list = self.embeddings.embed_documents(texts)
            
            self.vectorstore.add_documents(texts, embeddings_list, metadatas)
            
            return IngestionResponse(
                success=True, 
                doc_id=metadata["doc_id"], 
                filename=filename, 
                chunks_created=len(chunks), 
                message="Successfully ingested text."
            )
        except Exception as e:
            logger.error("Failed to ingest text", error=str(e))
            return IngestionResponse(success=False, message=str(e))

    def get_stats(self) -> KnowledgeBaseStats:
        stats = self.vectorstore.get_collection_stats()
        # In a real app, we'd query distinct categories, but for now we return basic stats
        return KnowledgeBaseStats(
            total_documents=0, # Hard to track without a separate DB
            total_chunks=stats.get("total_chunks", 0),
            categories={"OTHER": stats.get("total_chunks", 0)},
            last_updated=None
        )

    def search_documents(self, request: SearchRequest) -> List[SearchResult]:
        query_embedding = self.embeddings.embed_query(request.query)
        
        filter_metadata = None
        if request.categories:
            if len(request.categories) == 1:
                filter_metadata = {"category": request.categories[0]}
            else:
                filter_metadata = {"$or": [{"category": {"$eq": c}} for c in request.categories]}
                
        return self.vectorstore.similarity_search(
            query_embedding=query_embedding,
            top_k=request.top_k,
            filter_metadata=filter_metadata
        )

    def delete_document(self, doc_id: str) -> bool:
        # In Chroma, we'd need to fetch all chunk IDs for a doc_id to delete them.
        # This requires more advanced querying, simplified here.
        return False
