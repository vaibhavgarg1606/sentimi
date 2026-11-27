"""Chat orchestration: persist the user message, stream the LLM reply, persist the reply."""

import logging
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import ChatSession, Message
from app.schemas import DoneEvent, ErrorEvent, MetaEvent, SSEPayload, TokenEvent
from app.services.llm import ChatTurn, LLMClient, LLMError

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = "You are a supportive wellness assistant, not a therapist. Do not diagnose."

LLM_ERROR_MESSAGE = "The assistant is unavailable right now. Please try again."
INTERNAL_ERROR_MESSAGE = "Something went wrong on our side. Please try again."


class SessionNotFoundError(Exception):
    pass


@dataclass
class PreparedChat:
    """Everything needed to stream a reply, produced after the user message is saved."""

    session_id: uuid.UUID
    user_message_id: int
    turns: list[ChatTurn]


class ChatService:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        llm: LLMClient,
        history_limit: int,
    ) -> None:
        self._sessionmaker = sessionmaker
        self._llm = llm
        self._history_limit = history_limit

    async def prepare(
        self,
        session_id: uuid.UUID | None,
        text: str,
        client_message_id: uuid.UUID | None = None,
    ) -> PreparedChat:
        """Resolve/create the session, save the user message, load recent history.

        Runs before any bytes are streamed, so an unknown session is a normal HTTP 404.
        If `client_message_id` was already stored for this session (a retry), that message is
        reused and nothing new is inserted.
        """
        async with self._sessionmaker() as db:
            if session_id is None:
                chat_session = ChatSession(is_guest=True)
                db.add(chat_session)
                await db.flush()
                session_id = chat_session.id
            elif await db.get(ChatSession, session_id) is None:
                raise SessionNotFoundError(str(session_id))

            user_message = await self._find_by_client_id(db, session_id, client_message_id)
            if user_message is None:
                user_message = Message(
                    session_id=session_id,
                    sender="user",
                    content=text,
                    client_message_id=client_message_id,
                )
                db.add(user_message)
                try:
                    await db.commit()
                except IntegrityError:
                    # Two requests with the same id raced; the other one won. Use its row.
                    await db.rollback()
                    user_message = await self._find_by_client_id(db, session_id, client_message_id)
                    if user_message is None:
                        raise

            # Newest N messages (which include the one just saved), restored to chronological order.
            rows = await db.scalars(
                select(Message)
                .where(Message.session_id == session_id)
                .order_by(Message.id.desc())
                .limit(self._history_limit)
            )
            history = list(reversed(rows.all()))

        turns = [ChatTurn("system", SYSTEM_PROMPT)]
        turns += [
            ChatTurn("user" if m.sender == "user" else "assistant", m.content) for m in history
        ]
        return PreparedChat(session_id, user_message.id, turns)

    @staticmethod
    async def _find_by_client_id(
        db: AsyncSession, session_id: uuid.UUID, client_message_id: uuid.UUID | None
    ) -> Message | None:
        if client_message_id is None:
            return None
        return await db.scalar(
            select(Message).where(
                Message.session_id == session_id,
                Message.client_message_id == client_message_id,
            )
        )

    async def stream_reply(self, prepared: PreparedChat) -> AsyncIterator[SSEPayload]:
        """Yield meta, token..., then done - or an error event. Errors are never assistant text."""
        yield MetaEvent(session_id=prepared.session_id, message_id=prepared.user_message_id)

        started = time.perf_counter()
        parts: list[str] = []
        try:
            async for chunk in self._llm.stream(prepared.turns):
                parts.append(chunk)
                yield TokenEvent(text=chunk)
            reply = "".join(parts)
            if not reply.strip():
                raise LLMError("empty reply")
        except LLMError:
            # Nothing is saved as an assistant message on failure.
            logger.warning("llm_failed", extra={"session_id": str(prepared.session_id)})
            yield ErrorEvent(code="llm_error", message=LLM_ERROR_MESSAGE)
            return

        # latency covers the whole generation, from the LLM call to the last token.
        latency_ms = int((time.perf_counter() - started) * 1000)
        try:
            async with self._sessionmaker() as db:
                assistant = Message(
                    session_id=prepared.session_id,
                    sender="assistant",
                    content=reply,
                    latency_ms=latency_ms,
                )
                db.add(assistant)
                await db.commit()
        except Exception:
            logger.exception("save_assistant_failed")
            yield ErrorEvent(code="internal_error", message=INTERNAL_ERROR_MESSAGE)
            return

        yield DoneEvent(message_id=assistant.id, latency_ms=latency_ms)
