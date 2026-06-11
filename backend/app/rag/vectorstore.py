from typing import List, Dict, Optional
import uuid
import structlog
import chromadb
from chromadb.config import Settings
from app.core.config import get_settings
from app.models.document import SearchResult

logger = structlog.get_logger(__name__)

class ChromaVectorStore:
    def __init__(self):
        self.settings = get_settings()
        try:
            self.client = chromadb.HttpClient(
                host=self.settings.CHROMA_HOST,
                port=self.settings.CHROMA_PORT,
                settings=Settings(anonymized_telemetry=False)
            )
            self.client.heartbeat()
            logger.info("Connected to ChromaDB HTTP Client", host=self.settings.CHROMA_HOST, port=self.settings.CHROMA_PORT)
        except Exception as e:
            logger.warning("Failed to connect to ChromaDB HTTP Client, falling back to ephemeral client", error=str(e))
            self.client = chromadb.EphemeralClient()
            
        self.collection = self.get_or_create_collection()

    def get_or_create_collection(self):
        try:
            return self.client.get_or_create_collection(
                name=self.settings.CHROMA_COLLECTION,
                metadata={"hnsw:space": "cosine"}
            )
        except Exception as e:
            logger.error("Failed to get or create collection", error=str(e))
            raise

    def add_documents(self, documents: List[str], embeddings: List[List[float]], metadatas: List[Dict]) -> List[str]:
        doc_ids = [str(uuid.uuid4()) for _ in range(len(documents))]
        try:
            self.collection.add(
                ids=doc_ids,
                embeddings=embeddings,
                metadatas=metadatas,
                documents=documents
            )
            logger.info("Added documents to ChromaDB", count=len(documents))
            return doc_ids
        except Exception as e:
            logger.error("Error adding documents", error=str(e))
            raise

    def similarity_search(self, query_embedding: List[float], top_k: int = 5, filter_metadata: Optional[Dict] = None) -> List[SearchResult]:
        try:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=filter_metadata
            )
            
            search_results = []
            if not results["ids"] or not results["ids"][0]:
                return search_results
                
            for i in range(len(results["ids"][0])):
                search_results.append(SearchResult(
                    doc_id=results["ids"][0][i],
                    content=results["documents"][0][i],
                    source_file=results["metadatas"][0][i].get("source_file", "Unknown"),
                    category=results["metadatas"][0][i].get("category", "OTHER"),
                    similarity_score=1.0 - results["distances"][0][i], # convert distance to similarity
                    metadata=results["metadatas"][0][i]
                ))
            return search_results
        except Exception as e:
            logger.error("Error during similarity search", error=str(e))
            return []

    def delete_documents(self, doc_ids: List[str]) -> bool:
        try:
            self.collection.delete(ids=doc_ids)
            logger.info("Deleted documents", count=len(doc_ids))
            return True
        except Exception as e:
            logger.error("Error deleting documents", error=str(e))
            return False

    def get_collection_stats(self) -> dict:
        try:
            count = self.collection.count()
            return {
                "total_chunks": count,
                "collection_name": self.settings.CHROMA_COLLECTION
            }
        except Exception as e:
            logger.error("Error getting collection stats", error=str(e))
            return {"total_chunks": 0, "collection_name": self.settings.CHROMA_COLLECTION}

    def document_exists(self, doc_id: str) -> bool:
        try:
            result = self.collection.get(ids=[doc_id])
            return len(result["ids"]) > 0
        except Exception:
            return False
