"""FastAPI application factory. Run with: uvicorn app.main:create_app --factory"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import chat, sessions
from app.config import Settings, get_settings
from app.db import create_engine, create_sessionmaker, get_db
from app.logging_config import RequestIdMiddleware, configure_logging
from app.schemas import HealthOut
from app.services.chat_service import ChatService
from app.services.llm import LLMClient, build_llm_client


def create_app(settings: Settings | None = None, llm: LLMClient | None = None) -> FastAPI:
    """`settings` and `llm` can be injected (tests do this); otherwise they come from the env."""
    settings = settings or get_settings()
    configure_logging()

    engine = create_engine(settings.database_url)
    sessionmaker = create_sessionmaker(engine)
    llm = llm or build_llm_client(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = FastAPI(title="SENTIMI API", lifespan=lifespan)
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker
    app.state.chat_service = ChatService(sessionmaker, llm, settings.history_limit)

    # Added last = outermost, so the request ID is set for CORS preflight responses too.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestIdMiddleware)

    app.include_router(chat.router)
    app.include_router(sessions.router)

    @app.get("/healthz", response_model=HealthOut)
    async def healthz(db: Annotated[AsyncSession, Depends(get_db)]) -> HealthOut:
        try:
            await db.execute(text("SELECT 1"))
        except Exception:
            raise HTTPException(status_code=503, detail="Database unavailable") from None
        return HealthOut(status="ok", database="ok")

    return app
