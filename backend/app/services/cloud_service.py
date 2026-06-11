import json
import structlog
from typing import Dict, List
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import get_settings
from app.rag.retriever import SRERetriever
from app.rag.embeddings import GeminiEmbeddings
from app.rag.vectorstore import ChromaVectorStore
from app.rag.prompts.cloud import CLOUD_SYSTEM_PROMPT, CLOUD_TROUBLESHOOTING_TEMPLATE, CLOUD_BEST_PRACTICES

logger = structlog.get_logger(__name__)

class CloudService:
    def __init__(self):
        self.settings = get_settings()
        self.llm = ChatGoogleGenerativeAI(
            model=self.settings.GEMINI_MODEL,
            temperature=0.1,
            google_api_key=self.settings.GOOGLE_API_KEY
        )
        self.embeddings = GeminiEmbeddings()
        self.vectorstore = ChromaVectorStore()
        self.retriever = SRERetriever(self.embeddings, self.vectorstore)

    async def troubleshoot(self, cloud_provider: str, service: str, issue: str, error_message: str = "") -> dict:
        provider = cloud_provider.lower()
        if provider not in ["aws", "azure", "gcp"]:
            provider = "aws"
            
        logger.info("Cloud troubleshoot", provider=provider, service=service)
        
        search_query = f"{provider} {service} {issue} {error_message}"
        # Could filter by provider category if implemented
        formatted_context, _ = self.retriever.retrieve_with_context(search_query)
        
        prompt = CLOUD_TROUBLESHOOTING_TEMPLATE.format(
            cloud_provider=provider.upper(),
            service=service,
            issue=issue,
            error_message=error_message,
            context=formatted_context
        )
        
        messages = [
            ("system", CLOUD_SYSTEM_PROMPT),
            ("human", prompt)
        ]
        
        try:
            response = await self.llm.ainvoke(messages)
            content = response.content
            
            if content.startswith("```json"):
                content = content[7:-3]
            elif content.startswith("```"):
                content = content[3:-3]
                
            return json.loads(content.strip())
        except Exception as e:
            logger.error("Error in Cloud troubleshoot", error=str(e))
            return {
                "analysis": "Failed to analyze automatically.",
                "likely_causes": [],
                "cli_commands": [],
                "console_steps": "Check the cloud console for errors.",
                "best_practices": CLOUD_BEST_PRACTICES.get(provider, {}).get("reliability", ""),
                "documentation_links": []
            }

    def get_cost_optimization_tips(self, cloud_provider: str, service: str) -> List[str]:
        return [CLOUD_BEST_PRACTICES.get(cloud_provider.lower(), {}).get("cost", "Check cost explorer.")]

    def explain_iam_error(self, cloud_provider: str, error_message: str) -> dict:
        return {"explanation": "IAM error explanation not implemented."}
