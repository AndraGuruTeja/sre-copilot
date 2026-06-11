import json
import structlog
from typing import Dict, List, Optional
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import get_settings
from app.rag.retriever import SRERetriever
from app.rag.embeddings import GeminiEmbeddings
from app.rag.vectorstore import ChromaVectorStore
from app.rag.prompts.k8s import K8S_SYSTEM_PROMPT, K8S_TROUBLESHOOTING_TEMPLATE, K8S_COMMAND_SUGGESTIONS

logger = structlog.get_logger(__name__)

class K8sService:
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

    async def troubleshoot(self, issue_description: str, namespace: str = "default", resource_name: str = "", error_output: str = "", k8s_events: str = "") -> dict:
        logger.info("K8s troubleshoot", issue=issue_description)
        
        search_query = f"Kubernetes {issue_description} {error_output}"
        formatted_context, _ = self.retriever.retrieve_with_context(search_query, category_filter=["KUBERNETES"])
        
        # Simple heuristic to classify issue type
        issue_type = "Unknown"
        if "CrashLoopBackOff" in issue_description or "CrashLoopBackOff" in error_output:
            issue_type = "CrashLoopBackOff"
        elif "OOMKilled" in issue_description or "OOMKilled" in error_output:
            issue_type = "OOMKilled"
            
        prompt = K8S_TROUBLESHOOTING_TEMPLATE.format(
            issue_type=issue_type,
            namespace=namespace,
            resource_name=resource_name,
            error_output=f"{error_output}\n\nEvents:\n{k8s_events}",
            context=formatted_context
        )
        
        messages = [
            ("system", K8S_SYSTEM_PROMPT),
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
            logger.error("Error in K8s troubleshoot", error=str(e))
            return {
                "analysis": "Failed to analyze automatically.",
                "probable_causes": [],
                "kubectl_commands": self.get_diagnostic_commands(issue_type, namespace, resource_name),
                "next_steps": "Run the diagnostic commands manually.",
                "documentation_refs": []
            }

    def get_diagnostic_commands(self, issue_type: str, namespace: str = 'default', resource_name: str = '') -> List[Dict]:
        commands = K8S_COMMAND_SUGGESTIONS.get(issue_type, ["kubectl get events -n " + namespace])
        
        result = []
        for cmd in commands:
            cmd = cmd.replace("<namespace>", namespace).replace("<pod-name>", resource_name)
            result.append({
                "command": cmd,
                "purpose": "Gather diagnostics",
                "expected_output": "Check for errors"
            })
        return result

    def explain_k8s_event(self, event_text: str) -> str:
        return "Explanation not implemented."
