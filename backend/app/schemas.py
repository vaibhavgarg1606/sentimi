"""Pydantic request/response models and the SSE event payloads."""

import json
import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_serializer

MAX_MESSAGE_LENGTH = 2000

# Whitespace is stripped first, so "   " is rejected as empty.
MessageText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_LENGTH)
]


class ChatRequest(BaseModel):
    session_id: uuid.UUID | None = None
    # Idempotency key for the user message; see Message.client_message_id.
    client_message_id: uuid.UUID | None = None
    message: MessageText


class MessageOut(BaseModel):
    id: int
    sender: Literal["user", "assistant"]
    content: str
    created_at: datetime

    @field_serializer("created_at")
    def _as_utc(self, value: datetime) -> str:
        # SQLite returns naive datetimes; everything we store is UTC.
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.isoformat()


class HealthOut(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]


# --- SSE events. The class name -> event name mapping lives in SSE_EVENT_NAMES. ---


class MetaEvent(BaseModel):
    session_id: uuid.UUID
    message_id: int = Field(description="id of the saved USER message")


class TokenEvent(BaseModel):
    text: str


class DoneEvent(BaseModel):
    message_id: int = Field(description="id of the saved ASSISTANT message")
    latency_ms: int


class ErrorEvent(BaseModel):
    code: str
    message: str


SSE_EVENT_NAMES: dict[type[BaseModel], str] = {
    MetaEvent: "meta",
    TokenEvent: "token",
    DoneEvent: "done",
    ErrorEvent: "error",
}

SSEPayload = MetaEvent | TokenEvent | DoneEvent | ErrorEvent


def format_sse(payload: SSEPayload) -> str:
    """Serialize one event as an SSE frame: `event: <name>` + one-line JSON `data:`."""
    data = json.dumps(payload.model_dump(mode="json"), ensure_ascii=False)
    return f"event: {SSE_EVENT_NAMES[type(payload)]}\ndata: {data}\n\n"
