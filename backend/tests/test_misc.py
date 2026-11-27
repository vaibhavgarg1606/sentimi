import pytest

from app.config import Settings
from app.services.llm import (
    ChatTurn,
    FakeLLMClient,
    GeminiClient,
    LLMError,
    build_llm_client,
)

from .conftest import parse_sse


async def test_healthz_reports_ok(client):
    response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


async def test_request_id_is_generated_and_echoed(client):
    generated = await client.get("/healthz")
    echoed = await client.get("/healthz", headers={"X-Request-ID": "abc-123"})

    assert len(generated.headers["x-request-id"]) == 32
    assert echoed.headers["x-request-id"] == "abc-123"


async def test_request_id_is_present_on_streaming_response(client):
    response = await client.post("/api/chat", json={"message": "hi"})

    assert response.headers["x-request-id"]


async def test_cors_allows_configured_origin_only(client):
    allowed = await client.get("/healthz", headers={"Origin": "http://allowed.test"})
    blocked = await client.get("/healthz", headers={"Origin": "http://evil.test"})

    assert allowed.headers["access-control-allow-origin"] == "http://allowed.test"
    assert "access-control-allow-origin" not in blocked.headers


async def test_fake_client_streams_reply_in_chunks():
    llm = FakeLLMClient(reply="one two three")

    chunks = [c async for c in llm.stream([ChatTurn("user", "hi")])]

    assert len(chunks) == 3
    assert "".join(chunks) == "one two three"


async def test_fake_client_can_fail_midway():
    llm = FakeLLMClient(reply="one two three", fail_after_chunks=1)
    chunks = []

    with pytest.raises(LLMError):
        async for chunk in llm.stream([ChatTurn("user", "hi")]):
            chunks.append(chunk)

    assert chunks == ["one "]


def test_build_llm_client_selects_provider():
    assert isinstance(
        build_llm_client(Settings(llm_provider="fake", _env_file=None)), FakeLLMClient
    )
    with pytest.raises(ValueError):
        build_llm_client(Settings(llm_provider="gemini", _env_file=None))


class _StubChunk:
    def __init__(self, text):
        self.text = text


class _StubModels:
    def __init__(self, chunks=None, error=None):
        self.chunks, self.error, self.kwargs = chunks or [], error, None

    async def generate_content_stream(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error

        async def gen():
            for chunk in self.chunks:
                yield chunk

        return gen()


class _StubClient:
    def __init__(self, models):
        self.aio = type("Aio", (), {"models": models})()


async def test_gemini_client_maps_roles_and_streams_text():
    models = _StubModels([_StubChunk("Hel"), _StubChunk(None), _StubChunk("lo")])
    client = GeminiClient("key", "some-model", client=_StubClient(models))
    turns = [ChatTurn("system", "be kind"), ChatTurn("user", "hi"), ChatTurn("assistant", "hey")]

    chunks = [c async for c in client.stream(turns)]

    assert chunks == ["Hel", "lo"]
    assert models.kwargs["model"] == "some-model"
    assert [c.role for c in models.kwargs["contents"]] == ["user", "model"]
    assert models.kwargs["config"].system_instruction == "be kind"


async def test_gemini_client_wraps_sdk_errors_in_llm_error():
    client = GeminiClient("key", "m", client=_StubClient(_StubModels(error=RuntimeError("boom"))))

    with pytest.raises(LLMError):
        [c async for c in client.stream([ChatTurn("user", "hi")])]


async def test_gemini_failure_through_chat_endpoint_is_an_error_event(make_app):
    from httpx import ASGITransport, AsyncClient

    failing = GeminiClient("key", "m", client=_StubClient(_StubModels(error=RuntimeError("x"))))
    app = await make_app()
    app.state.chat_service._llm = failing
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        events = parse_sse((await c.post("/api/chat", json={"message": "hi"})).text)

    assert [name for name, _ in events] == ["meta", "error"]
