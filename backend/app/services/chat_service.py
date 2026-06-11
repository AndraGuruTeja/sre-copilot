import uuid
import structlog
from typing import AsyncGenerator, Dict, List, Optional
from datetime import datetime
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.memory import ConversationBufferWindowMemory
from langchain.chains import ConversationalRetrievalChain
from langchain_core.prompts import PromptTemplate

from app.core.config import get_settings
from app.rag.embeddings import GeminiEmbeddings
from app.rag.vectorstore import ChromaVectorStore
from app.rag.retriever import SRERetriever
from app.models.chat import ChatMessage, ChatResponse, SessionInfo, Role
from app.rag.prompts.sre_system import SRE_RAG_TEMPLATE

logger = structlog.get_logger(__name__)

class ChatService:
    def __init__(self):
        self.settings = get_settings()
        self.llm = ChatGoogleGenerativeAI(
            model=self.settings.GEMINI_MODEL,
            temperature=self.settings.TEMPERATURE,
            google_api_key=self.settings.GOOGLE_API_KEY,
            convert_system_message_to_human=True
        )
        self.embeddings = GeminiEmbeddings()
        self.vectorstore = ChromaVectorStore()
        self.retriever = SRERetriever(self.embeddings, self.vectorstore)
        self._sessions: Dict[str, dict] = {}

    def create_session(self, session_id: Optional[str] = None) -> str:
        if not session_id:
            session_id = str(uuid.uuid4())
        
        if session_id not in self._sessions:
            self._sessions[session_id] = {
                "memory": ConversationBufferWindowMemory(k=10, return_messages=True, memory_key="chat_history"),
                "created_at": datetime.utcnow(),
                "last_active": datetime.utcnow(),
                "messages": []
            }
            logger.info("Created new chat session", session_id=session_id)
        
        return session_id

    async def get_response(self, message: str, session_id: str, context_type: str = 'general', stream: bool = False) -> ChatResponse:
        self.create_session(session_id)
        session = self._sessions[session_id]
        session["last_active"] = datetime.utcnow()
        
        # Save user message
        user_msg = ChatMessage(role=Role.USER, content=message)
        session["messages"].append(user_msg)

        # Retrieve context
        formatted_context, citations = self.retriever.retrieve_with_context(message)
        
        # Build prompt
        prompt = SRE_RAG_TEMPLATE.format(context=formatted_context, question=message)
        
        # If not streaming, just get the full response
        response_text = ""
        try:
            result = await self.llm.ainvoke(prompt)
            response_text = result.content
        except Exception as e:
            logger.error("LLM Error", error=str(e))
            response_text = f"Sorry, an error occurred while processing your request: {e}"
            
        # Save AI message
        ai_msg = ChatMessage(
            role=Role.ASSISTANT, 
            content=response_text,
            sources=citations
        )
        session["messages"].append(ai_msg)
        
        # Manually updating memory for context
        session["memory"].save_context({"input": message}, {"output": response_text})
        
        return ChatResponse(
            message=response_text,
            session_id=session_id,
            sources=citations,
            model=self.settings.GEMINI_MODEL
        )

    async def stream_response(self, message: str, session_id: str, context_type: str = 'general') -> AsyncGenerator[str, None]:
        self.create_session(session_id)
        session = self._sessions[session_id]
        session["last_active"] = datetime.utcnow()
        
        user_msg = ChatMessage(role=Role.USER, content=message)
        session["messages"].append(user_msg)

        formatted_context, citations = self.retriever.retrieve_with_context(message)
        prompt = SRE_RAG_TEMPLATE.format(context=formatted_context, question=message)
        
        response_text = ""
        try:
            async for chunk in self.llm.astream(prompt):
                if chunk.content:
                    response_text += chunk.content
                    yield chunk.content
        except Exception as e:
            logger.error("LLM Stream Error", error=str(e))
            error_msg = f"Sorry, an error occurred: {e}"
            response_text += error_msg
            yield error_msg
            
        ai_msg = ChatMessage(
            role=Role.ASSISTANT, 
            content=response_text,
            sources=citations
        )
        session["messages"].append(ai_msg)
        session["memory"].save_context({"input": message}, {"output": response_text})

    def get_session_history(self, session_id: str) -> List[ChatMessage]:
        if session_id in self._sessions:
            return self._sessions[session_id]["messages"]
        return []

    def clear_session(self, session_id: str) -> bool:
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False

    def list_sessions(self) -> List[SessionInfo]:
        return [
            SessionInfo(
                session_id=sid,
                created_at=data["created_at"],
                message_count=len(data["messages"]),
                last_active=data["last_active"]
            )
            for sid, data in self._sessions.items()
        ]
