import uuid

import pytest


def send(client, message, conversation_id=None):
    payload = {"message": message}
    if conversation_id:
        payload["conversation_id"] = conversation_id
    return client.post("/api/chat", json=payload)


def test_first_message_creates_conversation(client):
    response = send(client, "Hello assistant")

    assert response.status_code == 200
    body = response.json()
    assert uuid.UUID(body["conversation_id"])
    assert body["user_message"]["role"] == "user"
    assert body["user_message"]["content"] == "Hello assistant"
    assert body["assistant_message"]["role"] == "assistant"
    assert "Hello assistant" in body["assistant_message"]["content"]


def test_follow_up_message_reuses_conversation(client):
    conversation_id = send(client, "First").json()["conversation_id"]

    response = send(client, "Second", conversation_id)

    assert response.status_code == 200
    assert response.json()["conversation_id"] == conversation_id

    detail = client.get(f"/api/conversations/{conversation_id}").json()
    assert [m["content"] for m in detail["messages"] if m["role"] == "user"] == [
        "First",
        "Second",
    ]
    assert len(detail["messages"]) == 4  # 2 user + 2 assistant


def test_message_is_trimmed(client):
    body = send(client, "   spaced out   ").json()
    assert body["user_message"]["content"] == "spaced out"


@pytest.mark.parametrize("bad_message", ["", "   ", "x" * 4001])
def test_invalid_message_is_rejected(client, bad_message):
    assert send(client, bad_message).status_code == 422


def test_unknown_conversation_returns_404(client):
    missing_id = str(uuid.uuid4())

    assert send(client, "Hi", missing_id).status_code == 404
    assert client.get(f"/api/conversations/{missing_id}").status_code == 404


def test_list_conversations_most_recent_first(client):
    older = send(client, "Older chat").json()["conversation_id"]
    newer = send(client, "Newer chat").json()["conversation_id"]

    ids = [c["id"] for c in client.get("/api/conversations").json()]
    assert ids == [newer, older]

    # Writing to the older conversation moves it to the top.
    send(client, "Bump", older)
    ids = [c["id"] for c in client.get("/api/conversations").json()]
    assert ids == [older, newer]


def test_long_first_message_is_truncated_for_title(client):
    send(client, "a" * 100)

    title = client.get("/api/conversations").json()[0]["title"]
    assert len(title) == 60
    assert title.endswith("…")
