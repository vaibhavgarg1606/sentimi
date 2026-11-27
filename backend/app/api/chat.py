"""POST /api/chat: validates, saves the user message, streams the reply over SSE."""

from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.schemas import ChatRequest, format_sse
from app.services.chat_service import ChatService, SessionNotFoundError

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat")
async def chat(body: ChatRequest, request: Request) -> StreamingResponse:
    service: ChatService = request.app.state.chat_service
    try:
        prepared = await service.prepare(body.session_id, body.message, body.client_message_id)
    except SessionNotFoundError:
        raise HTTPException(status_code=404, detail="Session not found") from None

    async def events() -> AsyncIterator[str]:
        async for event in service.stream_reply(prepared):
            yield format_sse(event)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        # no-cache/X-Accel-Buffering stop proxies from buffering the stream.
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
