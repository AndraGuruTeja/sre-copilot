from typing import List
from langchain_core.embeddings import Embeddings
import google.generativeai as genai
from google.api_core import exceptions
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import structlog
from app.core.config import get_settings

logger = structlog.get_logger(__name__)

class GeminiEmbeddings(Embeddings):
    def __init__(self):
        self.settings = get_settings()
        genai.configure(api_key=self.settings.GOOGLE_API_KEY)
        self.model_name = self.settings.GEMINI_EMBEDDING_MODEL

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((exceptions.ServiceUnavailable, exceptions.DeadlineExceeded, exceptions.TooManyRequests))
    )
    def _embed_batch(self, texts: List[str], task_type: str = "RETRIEVAL_DOCUMENT", title: str = None) -> List[List[float]]:
        logger.info("Embedding batch", size=len(texts), task_type=task_type)
        embeddings = []
        for text in texts:
            result = genai.embed_content(
                model=self.model_name,
                content=text,
                task_type=task_type,
                title=title
            )
            embeddings.append(result['embedding'])
        return embeddings

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        batch_size = 100
        all_embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            batch_embeddings = self._embed_batch(batch, task_type="RETRIEVAL_DOCUMENT")
            all_embeddings.extend(batch_embeddings)
        return all_embeddings

    def embed_query(self, text: str) -> List[float]:
        result = self._embed_batch([text], task_type="RETRIEVAL_QUERY")
        return result[0]
