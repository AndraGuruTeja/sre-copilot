import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse

from app.models.chat import ChatRequest, ChatResponse, SessionInfo, ChatMessage
from app.services.chat_service import ChatService

router = APIRouter(tags=["Chat"])

# Simple dependency injection
def get_chat_service() -> ChatService:
    return ChatService()

# Need a singleton or global for the service to retain memory, 
# but for FastAPI depends, it's fine if the service manages its state externally or as a singleton.
chat_service_instance = ChatService()

def get_shared_chat_service() -> ChatService:
    return chat_service_instance

@router.post("", response_model=ChatResponse)
async def chat(request: ChatRequest, service: ChatService = Depends(get_shared_chat_service)):
    """Send a message to the SRE Copilot and get a complete response."""
    return await service.get_response(
        message=request.message,
        session_id=request.session_id,
        context_type=request.context_type.value if request.context_type else "general",
        stream=False
    )

@router.post("/stream")
async def chat_stream(request: ChatRequest, service: ChatService = Depends(get_shared_chat_service)):
    """Send a message and stream the response back using Server-Sent Events (SSE)."""
    
    async def event_generator():
        try:
            async for chunk in service.stream_response(
                message=request.message,
                session_id=request.session_id,
                context_type=request.context_type.value if request.context_type else "general"
            ):
                # SSE format: data: {chunk}\n\n
                # We json dumps the chunk to safely encode newlines
                yield f"data: {json.dumps({'chunk': chunk})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
            yield "data: [DONE]\n\n"
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("/sessions", response_model=dict)
def create_session(service: ChatService = Depends(get_shared_chat_service)):
    """Create a new chat session."""
    session_id = service.create_session()
    return {"session_id": session_id}

@router.get("/sessions", response_model=List[SessionInfo])
def list_sessions(service: ChatService = Depends(get_shared_chat_service)):
    """List all active chat sessions."""
    return service.list_sessions()

@router.get("/sessions/{session_id}", response_model=List[ChatMessage])
def get_session_history(session_id: str, service: ChatService = Depends(get_shared_chat_service)):
    """Get the message history for a specific session."""
    history = service.get_session_history(session_id)
    if not history and session_id not in [s.session_id for s in service.list_sessions()]:
        raise HTTPException(status_code=404, detail="Session not found")
    return history

@router.delete("/sessions/{session_id}")
def clear_session(session_id: str, service: ChatService = Depends(get_shared_chat_service)):
    """Delete a chat session and its memory."""
    if service.clear_session(session_id):
        return {"status": "success", "message": f"Session {session_id} deleted."}
    raise HTTPException(status_code=404, detail="Session not found")
