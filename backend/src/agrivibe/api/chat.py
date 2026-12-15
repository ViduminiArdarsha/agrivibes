from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException

from agrivibe.dependencies import get_chat_service
from agrivibe.models.chat import ChatRequest, ChatResponse, Thread, ThreadSummary
from agrivibe.service.chatting import ChatService, UnknownThread

router = APIRouter(tags=["agents"])


@router.post("/chat")
async def chat(request: ChatRequest, service: Annotated[ChatService, Depends(get_chat_service)]) -> ChatResponse:
    """Chat with AgriVibe. The orchestrator decides which specialist agents to call."""
    try:
        return await service.chat(request.message, request.user_id, request.thread_id)
    except UnknownThread:
        raise HTTPException(404, "Conversation not found") from None


FarmerId = Annotated[str, Header(alias="X-Farmer-ID", min_length=1, max_length=100)]


@router.get("/threads")
async def list_threads(user_id: FarmerId, service: Annotated[ChatService, Depends(get_chat_service)]) -> list[ThreadSummary]:
    return service.list_threads(user_id)


@router.get("/threads/{thread_id}")
async def get_thread(
    thread_id: str, user_id: FarmerId, service: Annotated[ChatService, Depends(get_chat_service)]
) -> Thread:
    try:
        return service.get_thread(thread_id, user_id)
    except UnknownThread:
        raise HTTPException(404, "Conversation not found") from None
