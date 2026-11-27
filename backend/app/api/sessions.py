"""GET /api/sessions/{id}/messages: conversation history for a session."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import ChatSession, Message
from app.schemas import MessageOut

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


# Deliberately no "list all sessions" endpoint: without auth it would expose other guests' sessions.
@router.get("/{session_id}/messages", response_model=list[MessageOut])
async def get_messages(
    session_id: uuid.UUID, db: Annotated[AsyncSession, Depends(get_db)]
) -> list[Message]:
    if await db.get(ChatSession, session_id) is None:
        raise HTTPException(status_code=404, detail="Session not found")
    result = await db.scalars(
        select(Message).where(Message.session_id == session_id).order_by(Message.id)
    )
    return list(result.all())
