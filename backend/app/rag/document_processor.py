import hashlib
import json
import re
from typing import List, Dict, Any
from datetime import datetime
import httpx
from pypdf import PdfReader
import markdownify
from unstructured.partition.text import partition_text
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
import structlog
from app.core.config import get_settings

logger = structlog.get_logger(__name__)

class DocumentProcessor:
    def __init__(self):
        self.settings = get_settings()
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.settings.CHUNK_SIZE,
            chunk_overlap=self.settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", " ", ""]
        )

    def _clean_text(self, text: str) -> str:
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _get_hash(self, text: str) -> str:
        return hashlib.md5(text.encode('utf-8')).hexdigest()

    def _create_chunks(self, text: str, metadata: Dict[str, Any]) -> List[Document]:
        cleaned_text = self._clean_text(text)
        chunks = self.text_splitter.create_documents([cleaned_text], metadatas=[metadata])
        
        processed_chunks = []
        seen_hashes = set()
        
        for i, chunk in enumerate(chunks):
            content_hash = self._get_hash(chunk.page_content)
            if content_hash not in seen_hashes:
                seen_hashes.add(content_hash)
                chunk.metadata.update({
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "chunk_hash": content_hash,
                    "ingested_at": datetime.utcnow().isoformat()
                })
                processed_chunks.append(chunk)
                
        logger.info("Created chunks", total=len(chunks), unique=len(processed_chunks), source=metadata.get("source_file", "unknown"))
        return processed_chunks

    def process_text(self, text: str, metadata: Dict[str, Any]) -> List[Document]:
        return self._create_chunks(text, metadata)

    def process_file(self, file_path: str, metadata: Dict[str, Any]) -> List[Document]:
        logger.info("Processing file", file_path=file_path)
        content = ""
        
        try:
            if file_path.endswith('.pdf'):
                reader = PdfReader(file_path)
                for page in reader.pages:
                    content += page.extract_text() + "\n\n"
            elif file_path.endswith('.json'):
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    content = json.dumps(data, indent=2)
            else: # .md, .txt
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
            if not metadata.get("source_file"):
                metadata["source_file"] = file_path
                
            return self._create_chunks(content, metadata)
            
        except Exception as e:
            logger.error("Failed to process file", file_path=file_path, error=str(e))
            raise

    async def process_url(self, url: str, metadata: Dict[str, Any]) -> List[Document]:
        logger.info("Processing URL", url=url)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(url)
                response.raise_for_status()
                
                content_type = response.headers.get('content-type', '')
                content = ""
                
                if 'application/json' in content_type:
                    content = json.dumps(response.json(), indent=2)
                elif 'text/html' in content_type:
                    content = markdownify.markdownify(response.text)
                else:
                    content = response.text
                    
                if not metadata.get("source_file"):
                    metadata["source_file"] = url
                    
                return self._create_chunks(content, metadata)
                
        except Exception as e:
            logger.error("Failed to process URL", url=url, error=str(e))
            raise
