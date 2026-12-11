from functools import lru_cache

from fastapi import APIRouter, HTTPException, Depends

from src.schemas.chat_schema import (
    ChatRequest,
    ChatResponse
)

from src.services.chat_service import generate_response
from src.services.rag import RAGService

from src.infra.database import (
    get_all_messages,
    clear_session_history
)


router = APIRouter()


@lru_cache(maxsize=1)
def get_rag_service() -> RAGService:
    return RAGService()


# Normal Chat Endpoint

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):

    response = await generate_response(
        session_id=request.session_id,
        message=request.message
    )

    return ChatResponse(
        session_id=request.session_id,
        response=response
    )


# RAG Chat Endpoint

@router.post("/chat/rag", response_model=ChatResponse)
async def rag_chat(
    request: ChatRequest,
    rag_service: RAGService = Depends(get_rag_service)
):

    question = request.message.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty"
        )

    response = await rag_service.query(
        session_id=str(request.session_id),
        question=question
    )

    return ChatResponse(
        session_id=request.session_id,
        response=response
    )


# Get Chat History

@router.get("/history/{session_id}")
async def get_history(session_id: str):

    messages = await get_all_messages(session_id)

    if not messages:
        raise HTTPException(
            status_code=404,
            detail="Session not found or history is empty"
        )

    return {
        "session_id": session_id,
        "messages": [
            {
                "role": message.type,
                "content": message.text()
            }
            for message in messages
        ]
    }


# Delete Chat History

@router.delete("/history/{session_id}")
async def delete_history(session_id: str):

    deleted = await clear_session_history(session_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Session not found or history is empty"
        )

    return {
        "message": "Chat history cleared successfully"
    }