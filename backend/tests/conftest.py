import json
import os
from collections.abc import AsyncIterator, Callable

import httpx
import pytest
from fastapi import FastAPI

from app.config import Settings
from app.main import create_app
from app.models import Base
from app.services.llm import FakeLLMClient

AppFactory = Callable[..., FastAPI]


def parse_sse(body: str) -> list[tuple[str, dict]]:
    """Parse an SSE body into [(event_name, data_dict), ...]."""
    events = []
    for frame in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in frame.split("\n"))
        events.append((lines["event"], json.loads(lines["data"])))
    return events


@pytest.fixture
def llm() -> FakeLLMClient:
    return FakeLLMClient()


@pytest.fixture
async def make_app(tmp_path, llm: FakeLLMClient) -> AsyncIterator[AppFactory]:
    """Build an app on a fresh schema (SQLite file; set TEST_DATABASE_URL to use Postgres)."""
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
    created: list[FastAPI] = []

    async def _make(**overrides) -> FastAPI:
        settings = Settings(
            database_url=url,
            llm_provider="fake",
            cors_origins="http://allowed.test",
            _env_file=None,
            **overrides,
        )
        app = create_app(settings, llm=llm)
        async with app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        created.append(app)
        return app

    yield _make

    for app in created:
        async with app.state.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await app.state.engine.dispose()


@pytest.fixture
async def app(make_app) -> FastAPI:
    return await make_app()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
