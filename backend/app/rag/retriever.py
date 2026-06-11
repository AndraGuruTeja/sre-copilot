from typing import List, Tuple, Dict, Optional
import structlog
from app.rag.embeddings import GeminiEmbeddings
from app.rag.vectorstore import ChromaVectorStore
from app.models.chat import SourceCitation
from app.core.config import get_settings

logger = structlog.get_logger(__name__)

class SRERetriever:
    def __init__(self, embeddings: GeminiEmbeddings, vectorstore: ChromaVectorStore):
        self.embeddings = embeddings
        self.vectorstore = vectorstore
        self.settings = get_settings()

    def retrieve(self, query: str, top_k: int = 5, category_filter: Optional[List[str]] = None, min_similarity: float = 0.0) -> List[SourceCitation]:
        logger.info("Retrieving context", query=query, top_k=top_k, category_filter=category_filter)
        
        try:
            query_embedding = self.embeddings.embed_query(query)
            
            filter_metadata = None
            if category_filter:
                if len(category_filter) == 1:
                    filter_metadata = {"category": category_filter[0]}
                else:
                    filter_metadata = {"$or": [{"category": {"$eq": c}} for c in category_filter]}
                    
            search_results = self.vectorstore.similarity_search(
                query_embedding=query_embedding,
                top_k=top_k,
                filter_metadata=filter_metadata
            )
            
            citations = []
            for result in search_results:
                if result.similarity_score >= min_similarity:
                    citations.append(SourceCitation(
                        document_id=result.doc_id,
                        content_snippet=result.content[:300] + "..." if len(result.content) > 300 else result.content,
                        source_file=result.source_file,
                        similarity_score=result.similarity_score
                    ))
                    
            logger.info("Retrieved citations", count=len(citations))
            return citations
            
        except Exception as e:
            logger.error("Error during retrieval", error=str(e))
            return []

    def retrieve_with_context(self, query: str, top_k: int = 5, category_filter: Optional[List[str]] = None) -> Tuple[str, List[SourceCitation]]:
        citations = self.retrieve(query, top_k, category_filter)
        
        if not citations:
            return "No relevant context found in the knowledge base.", []
            
        context_parts = []
        for i, citation in enumerate(citations):
            # In a real implementation we would fetch the full content, but for this demo 
            # we'll assume the VectorStore returns the full snippet in `content_snippet` 
            # or we fetch it. Let's adjust to fetch full content from vector store.
            pass
            
        # Refined retrieve for full context
        try:
            query_embedding = self.embeddings.embed_query(query)
            search_results = self.vectorstore.similarity_search(
                query_embedding=query_embedding,
                top_k=top_k
            )
            
            context_parts = []
            citations = []
            
            for i, result in enumerate(search_results):
                context_parts.append(f"[Source {i+1}: {result.source_file} (Category: {result.category})]\n{result.content}\n")
                citations.append(SourceCitation(
                    document_id=result.doc_id,
                    content_snippet=result.content[:300] + "..." if len(result.content) > 300 else result.content,
                    source_file=result.source_file,
                    similarity_score=result.similarity_score
                ))
                
            formatted_context = "\n".join(context_parts)
            return formatted_context, citations
            
        except Exception as e:
            logger.error("Error formatting context", error=str(e))
            return "Error retrieving context.", []
