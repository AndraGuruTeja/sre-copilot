import re
import uuid
import structlog
from datetime import datetime
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import get_settings
from app.rag.retriever import SRERetriever
from app.rag.embeddings import GeminiEmbeddings
from app.rag.vectorstore import ChromaVectorStore
from app.models.rca import RCARequest, RCAReport, RCASection
from app.rag.prompts.rca import RCA_GENERATION_SYSTEM_PROMPT, RCA_GENERATION_TEMPLATE

logger = structlog.get_logger(__name__)

class RCAService:
    def __init__(self):
        self.settings = get_settings()
        self.llm = ChatGoogleGenerativeAI(
            model=self.settings.GEMINI_MODEL,
            temperature=0.2, # Slightly higher for more fluid writing
            google_api_key=self.settings.GOOGLE_API_KEY,
            max_tokens=4096
        )
        self.embeddings = GeminiEmbeddings()
        self.vectorstore = ChromaVectorStore()
        self.retriever = SRERetriever(self.embeddings, self.vectorstore)

    async def generate_rca(self, request: RCARequest) -> RCAReport:
        logger.info("Generating RCA", title=request.title)
        
        search_query = f"{request.title} {request.incident_description}"
        formatted_context, _ = self.retriever.retrieve_with_context(search_query)
        
        timeline_str = "\n".join([f"- {t.time}: {t.event} ({t.actor})" for t in request.timeline_events])
        contrib_factors_str = "\n".join([f"- {f}" for f in request.contributing_factors])
        
        prompt = RCA_GENERATION_TEMPLATE.format(
            title=request.title,
            incident_date=request.incident_date.isoformat(),
            incident_duration_minutes=request.incident_duration_minutes,
            severity=request.severity.value,
            affected_systems=", ".join(request.affected_systems),
            incident_description=request.incident_description,
            timeline_events=timeline_str,
            root_cause_summary=request.root_cause_summary,
            contributing_factors=contrib_factors_str,
            context=formatted_context
        )
        
        messages = [
            ("system", RCA_GENERATION_SYSTEM_PROMPT),
            ("human", prompt)
        ]
        
        try:
            response = await self.llm.ainvoke(messages)
            markdown_content = response.content
            
            # Simple regex to extract sections
            sections = self._parse_markdown_sections(markdown_content)
            
            report = RCAReport(
                report_id=str(uuid.uuid4()),
                title=request.title,
                generated_at=datetime.utcnow(),
                severity=request.severity,
                executive_summary=sections.get("Executive Summary", ""),
                impact_assessment=sections.get("Impact Assessment", ""),
                timeline=request.timeline_events, # Use original structured data
                root_cause_analysis=sections.get("Root Cause Analysis", ""),
                contributing_factors=sections.get("Contributing Factors", ""),
                corrective_actions=[], # We'd parse these from the markdown table ideally
                preventive_actions=[],
                lessons_learned=sections.get("Lessons Learned", ""),
                full_markdown=markdown_content
            )
            
            return report
            
        except Exception as e:
            logger.error("Error generating RCA", error=str(e))
            raise

    def _parse_markdown_sections(self, markdown: str) -> dict:
        """Naive parser to extract text between ## headers."""
        sections = {}
        current_header = None
        current_content = []
        
        for line in markdown.split('\n'):
            if line.startswith('## '):
                if current_header:
                    sections[current_header] = '\n'.join(current_content).strip()
                current_header = line[3:].strip()
                current_content = []
            elif current_header:
                current_content.append(line)
                
        if current_header:
            sections[current_header] = '\n'.join(current_content).strip()
            
        return sections

    def format_as_markdown(self, report: RCAReport) -> str:
        return report.full_markdown

    def format_as_html(self, report: RCAReport) -> str:
        import markdownify # In a real app we'd use markdown to html converter
        return "<p>HTML conversion not implemented</p>"
