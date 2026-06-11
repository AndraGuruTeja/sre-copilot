import json
import structlog
from typing import Dict, List
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import get_settings
from app.rag.retriever import SRERetriever
from app.rag.embeddings import GeminiEmbeddings
from app.rag.vectorstore import ChromaVectorStore
from app.rag.prompts.linux import LINUX_SYSTEM_PROMPT, LINUX_TROUBLESHOOTING_TEMPLATE, LINUX_DIAGNOSTIC_COMMANDS

logger = structlog.get_logger(__name__)

class LinuxService:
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

    async def troubleshoot(self, issue_type: str, symptoms: str, system_info: str = "") -> dict:
        logger.info("Linux troubleshoot", issue=issue_type)
        
        search_query = f"Linux {issue_type} {symptoms} {system_info}"
        formatted_context, _ = self.retriever.retrieve_with_context(search_query, category_filter=["LINUX"])
        
        prompt = LINUX_TROUBLESHOOTING_TEMPLATE.format(
            issue_type=issue_type,
            symptoms=symptoms,
            system_info=system_info,
            context=formatted_context
        )
        
        messages = [
            ("system", LINUX_SYSTEM_PROMPT),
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
            logger.error("Error in Linux troubleshoot", error=str(e))
            return {
                "analysis": "Failed to analyze automatically.",
                "diagnostic_commands": self.get_diagnostic_playbook(issue_type),
                "resolution_steps": "Run the diagnostic commands manually.",
                "monitoring_recommendations": "Setup system monitoring."
            }

    def explain_command_output(self, command: str, output: str) -> str:
        return "Explanation not implemented."

    def get_diagnostic_playbook(self, issue_type: str) -> List[Dict]:
        return LINUX_DIAGNOSTIC_COMMANDS.get(issue_type.lower(), [])
