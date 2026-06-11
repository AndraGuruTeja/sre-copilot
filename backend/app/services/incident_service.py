import json
import uuid
from typing import List
import structlog
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import ValidationError

from app.core.config import get_settings
from app.rag.retriever import SRERetriever
from app.rag.embeddings import GeminiEmbeddings
from app.rag.vectorstore import ChromaVectorStore
from app.models.incident import IncidentInput, IncidentAnalysis, IncidentType
from app.rag.prompts.incident import INCIDENT_ANALYSIS_SYSTEM_PROMPT, INCIDENT_ANALYSIS_TEMPLATE

logger = structlog.get_logger(__name__)

class IncidentService:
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

    async def analyze_incident(self, input_data: IncidentInput) -> IncidentAnalysis:
        logger.info("Analyzing incident", title=input_data.title)
        
        # 1. Build a search query from the incident
        search_query = f"{input_data.title} {input_data.description}"
        if input_data.error_messages:
            search_query += " " + " ".join(input_data.error_messages)
            
        # 2. Retrieve context
        formatted_context, _ = self.retriever.retrieve_with_context(search_query)
        
        # 3. Format prompt
        prompt = INCIDENT_ANALYSIS_TEMPLATE.format(
            incident_title=input_data.title,
            severity=input_data.severity.value,
            description=input_data.description,
            error_messages="\n".join(input_data.error_messages) if input_data.error_messages else "None provided",
            k8s_events=input_data.k8s_events or "None provided",
            logs=input_data.logs or "None provided",
            prometheus_alerts=input_data.prometheus_alerts or "None provided",
            context=formatted_context
        )
        
        # We need to explicitly instruct the LLM to return JSON
        messages = [
            ("system", INCIDENT_ANALYSIS_SYSTEM_PROMPT),
            ("human", prompt)
        ]
        
        try:
            # 4. Call LLM
            response = await self.llm.ainvoke(messages)
            
            # 5. Parse JSON
            content = response.content
            # Clean up potential markdown formatting around JSON
            if content.startswith("```json"):
                content = content[7:-3]
            elif content.startswith("```"):
                content = content[3:-3]
                
            parsed_json = json.loads(content.strip())
            
            # Sort root causes
            if "root_causes" in parsed_json:
                parsed_json["root_causes"].sort(key=lambda x: x.get("probability", 0), reverse=True)
                
            # 6. Build response
            return IncidentAnalysis(
                incident_id=str(uuid.uuid4()),
                title=input_data.title,
                severity=input_data.severity,
                summary=parsed_json.get("summary", "Analysis failed to produce a summary."),
                root_causes=parsed_json.get("root_causes", []),
                remediation_actions=parsed_json.get("remediation_actions", []),
                escalation_needed=parsed_json.get("escalation_needed", False),
                similar_incidents=[] # We'd query this separately
            )
            
        except json.JSONDecodeError as e:
            logger.error("Failed to parse LLM JSON", error=str(e), content=response.content)
            raise ValueError(f"Failed to generate structured analysis: {e}")
        except ValidationError as e:
            logger.error("Failed to validate IncidentAnalysis", error=str(e))
            raise ValueError(f"Invalid analysis structure generated: {e}")
        except Exception as e:
            logger.error("Error during incident analysis", error=str(e))
            raise

    def get_similar_incidents(self, description: str, top_k: int = 3) -> List[str]:
        # Would query the vector store for 'Incident Report' category
        return []

    def generate_runbook_steps(self, incident_type: IncidentType) -> List[str]:
        # Return standard steps based on enum
        return ["Acknowledge alert", "Check dashboard", "Follow specific runbook"]
