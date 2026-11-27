import uuid

from .conftest import parse_sse


async def test_history_returns_messages_in_order(client):
    first = parse_sse((await client.post("/api/chat", json={"message": "one"})).text)
    session_id = first[0][1]["session_id"]
    await client.post("/api/chat", json={"session_id": session_id, "message": "two"})

    response = await client.get(f"/api/sessions/{session_id}/messages")

    assert response.status_code == 200
    messages = response.json()
    assert [m["sender"] for m in messages] == ["user", "assistant", "user", "assistant"]
    assert [m["content"] for m in messages][::2] == ["one", "two"]
    ids = [m["id"] for m in messages]
    assert ids == sorted(ids)
    assert messages[0]["created_at"].endswith("+00:00")


async def test_history_of_unknown_session_is_404(client):
    response = await client.get(f"/api/sessions/{uuid.uuid4()}/messages")

    assert response.status_code == 404


async def test_history_with_invalid_id_is_422(client):
    response = await client.get("/api/sessions/not-a-uuid/messages")

    assert response.status_code == 422


async def test_histories_of_different_sessions_do_not_mix(client):
    a = parse_sse((await client.post("/api/chat", json={"message": "from A"})).text)
    b = parse_sse((await client.post("/api/chat", json={"message": "from B"})).text)

    history_a = (await client.get(f"/api/sessions/{a[0][1]['session_id']}/messages")).json()
    history_b = (await client.get(f"/api/sessions/{b[0][1]['session_id']}/messages")).json()

    assert history_a[0]["content"] == "from A"
    assert history_b[0]["content"] == "from B"
    assert len(history_a) == len(history_b) == 2
