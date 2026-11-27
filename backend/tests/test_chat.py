import uuid

import httpx
import pytest

from app.schemas import MAX_MESSAGE_LENGTH
from app.services.llm import FakeLLMClient

from .conftest import parse_sse


async def _history(client: httpx.AsyncClient, session_id: str) -> list[dict]:
    response = await client.get(f"/api/sessions/{session_id}/messages")
    assert response.status_code == 200
    return response.json()


async def test_chat_streams_events_in_order_and_saves_both_messages(client, llm):
    response = await client.post("/api/chat", json={"message": "I feel anxious"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    names = [name for name, _ in events]
    assert names[0] == "meta"
    assert names[-1] == "done"
    assert names[1:-1] and set(names[1:-1]) == {"token"}

    meta, done = events[0][1], events[-1][1]
    streamed = "".join(data["text"] for name, data in events if name == "token")
    assert streamed == llm.reply
    assert done["latency_ms"] >= 0

    history = await _history(client, meta["session_id"])
    assert [(m["sender"], m["content"]) for m in history] == [
        ("user", "I feel anxious"),
        ("assistant", llm.reply),
    ]
    assert history[0]["id"] == meta["message_id"]
    assert history[1]["id"] == done["message_id"]


async def test_chat_without_session_id_creates_guest_session_and_reuses_it(client):
    first = parse_sse((await client.post("/api/chat", json={"message": "hi"})).text)
    session_id = first[0][1]["session_id"]

    second = parse_sse(
        (await client.post("/api/chat", json={"session_id": session_id, "message": "again"})).text
    )

    assert second[0][1]["session_id"] == session_id
    assert [m["content"] for m in await _history(client, session_id)][::2] == ["hi", "again"]


async def test_llm_receives_system_prompt_and_history(client, llm):
    first = parse_sse((await client.post("/api/chat", json={"message": "one"})).text)
    session_id = first[0][1]["session_id"]
    await client.post("/api/chat", json={"session_id": session_id, "message": "two"})

    turns = llm.calls[-1]
    assert turns[0].role == "system"
    assert "not a therapist" in turns[0].content
    assert [(t.role, t.content) for t in turns[1:]] == [
        ("user", "one"),
        ("assistant", llm.reply),
        ("user", "two"),
    ]


async def test_history_is_limited_to_last_n_messages(make_app, llm):
    app = await make_app(history_limit=2)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        first = parse_sse((await c.post("/api/chat", json={"message": "one"})).text)
        await c.post("/api/chat", json={"session_id": first[0][1]["session_id"], "message": "two"})

    # Stored: one, reply, two -> only the last 2 are sent.
    assert [(t.role, t.content) for t in llm.calls[-1][1:]] == [
        ("assistant", llm.reply),
        ("user", "two"),
    ]


@pytest.mark.parametrize(
    "body",
    [
        {"message": ""},
        {"message": "   \n "},
        {"message": "x" * (MAX_MESSAGE_LENGTH + 1)},
        {},
        {"message": "ok", "session_id": "not-a-uuid"},
    ],
)
async def test_chat_rejects_invalid_requests(client, llm, body):
    response = await client.post("/api/chat", json=body)

    assert response.status_code == 422
    assert llm.calls == []


async def test_chat_accepts_message_of_max_length(client):
    response = await client.post("/api/chat", json={"message": "x" * MAX_MESSAGE_LENGTH})

    assert response.status_code == 200


async def test_chat_unknown_session_returns_404(client):
    response = await client.post(
        "/api/chat", json={"session_id": "00000000-0000-0000-0000-000000000000", "message": "hi"}
    )

    assert response.status_code == 404


@pytest.mark.parametrize("fail_after", [0, 2])
async def test_llm_failure_emits_error_event_and_saves_no_assistant_message(
    client, llm: FakeLLMClient, fail_after
):
    llm.fail_after_chunks = fail_after

    response = await client.post("/api/chat", json={"message": "hello"})

    assert response.status_code == 200
    events = parse_sse(response.text)
    names = [name for name, _ in events]
    assert names[0] == "meta"
    assert names[-1] == "error"
    assert "done" not in names
    assert names.count("token") == fail_after
    assert events[-1][1]["code"] == "llm_error"

    history = await _history(client, events[0][1]["session_id"])
    assert [m["sender"] for m in history] == ["user"]


async def test_empty_llm_reply_is_an_error_not_an_empty_assistant_message(client, llm):
    llm.reply = ""
    llm.fail_after_chunks = None

    events = parse_sse((await client.post("/api/chat", json={"message": "hello"})).text)

    assert events[-1][0] == "error"
    assert [m["sender"] for m in await _history(client, events[0][1]["session_id"])] == ["user"]


async def test_retry_with_same_client_message_id_does_not_duplicate_user_message(client, llm):
    cid = str(uuid.uuid4())
    llm.fail_after_chunks = 0
    first = parse_sse(
        (await client.post("/api/chat", json={"message": "hello", "client_message_id": cid})).text
    )
    session_id = first[0][1]["session_id"]
    assert first[-1][0] == "error"

    llm.fail_after_chunks = None
    second = parse_sse(
        (
            await client.post(
                "/api/chat",
                json={"session_id": session_id, "message": "hello", "client_message_id": cid},
            )
        ).text
    )

    assert second[-1][0] == "done"
    assert second[0][1]["message_id"] == first[0][1]["message_id"]
    history = await _history(client, session_id)
    assert [(m["sender"], m["content"]) for m in history] == [
        ("user", "hello"),
        ("assistant", llm.reply),
    ]
    # The retried LLM call still sees the user message exactly once.
    assert [t.content for t in llm.calls[-1] if t.role == "user"] == ["hello"]


async def test_different_client_message_ids_are_stored_separately(client):
    first = parse_sse(
        (
            await client.post(
                "/api/chat", json={"message": "same", "client_message_id": str(uuid.uuid4())}
            )
        ).text
    )
    session_id = first[0][1]["session_id"]
    await client.post(
        "/api/chat",
        json={
            "session_id": session_id,
            "message": "same",
            "client_message_id": str(uuid.uuid4()),
        },
    )

    history = await _history(client, session_id)
    assert [m["sender"] for m in history].count("user") == 2


async def test_client_message_id_is_scoped_to_its_session(client):
    cid = str(uuid.uuid4())
    a = parse_sse(
        (await client.post("/api/chat", json={"message": "a", "client_message_id": cid})).text
    )
    b = parse_sse(
        (await client.post("/api/chat", json={"message": "b", "client_message_id": cid})).text
    )

    assert a[0][1]["session_id"] != b[0][1]["session_id"]
    assert (await _history(client, b[0][1]["session_id"]))[0]["content"] == "b"


async def test_invalid_client_message_id_is_rejected(client):
    response = await client.post("/api/chat", json={"message": "hi", "client_message_id": "nope"})

    assert response.status_code == 422
