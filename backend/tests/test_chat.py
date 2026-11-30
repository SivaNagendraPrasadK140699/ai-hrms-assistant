import uuid

import pytest


@pytest.fixture()
def send(client, auth_headers):
    """send("text", conversation_id=None, headers=None) -> response"""

    def _send(message, conversation_id=None, headers=None):
        payload = {"message": message}
        if conversation_id:
            payload["conversation_id"] = conversation_id
        return client.post("/api/chat", json=payload, headers=headers or auth_headers)

    return _send


def test_first_message_creates_conversation(send):
    response = send("Hello assistant")

    assert response.status_code == 200
    body = response.json()
    assert uuid.UUID(body["conversation_id"])
    assert body["user_message"]["role"] == "user"
    assert body["user_message"]["content"] == "Hello assistant"
    assert body["assistant_message"]["role"] == "assistant"
    assert "Hello assistant" in body["assistant_message"]["content"]


def test_follow_up_message_reuses_conversation(client, send, auth_headers):
    conversation_id = send("First").json()["conversation_id"]

    response = send("Second", conversation_id)

    assert response.status_code == 200
    assert response.json()["conversation_id"] == conversation_id

    detail = client.get(f"/api/conversations/{conversation_id}", headers=auth_headers).json()
    assert [m["content"] for m in detail["messages"] if m["role"] == "user"] == [
        "First",
        "Second",
    ]
    assert len(detail["messages"]) == 4  # 2 user + 2 assistant


def test_message_is_trimmed(send):
    body = send("   spaced out   ").json()
    assert body["user_message"]["content"] == "spaced out"


@pytest.mark.parametrize("bad_message", ["", "   ", "x" * 4001])
def test_invalid_message_is_rejected(send, bad_message):
    assert send(bad_message).status_code == 422


def test_unknown_conversation_returns_404(client, send, auth_headers):
    missing_id = str(uuid.uuid4())

    assert send("Hi", missing_id).status_code == 404
    assert client.get(f"/api/conversations/{missing_id}", headers=auth_headers).status_code == 404


def test_list_conversations_most_recent_first(client, send, auth_headers):
    older = send("Older chat").json()["conversation_id"]
    newer = send("Newer chat").json()["conversation_id"]

    ids = [c["id"] for c in client.get("/api/conversations", headers=auth_headers).json()]
    assert ids == [newer, older]

    # Writing to the older conversation moves it to the top.
    send("Bump", older)
    ids = [c["id"] for c in client.get("/api/conversations", headers=auth_headers).json()]
    assert ids == [older, newer]


def test_long_first_message_is_truncated_for_title(client, send, auth_headers):
    send("a" * 100)

    title = client.get("/api/conversations", headers=auth_headers).json()[0]["title"]
    assert len(title) == 60
    assert title.endswith("…")


# ---- Authentication & isolation ----------------------------------------------


@pytest.mark.parametrize(
    "method, path",
    [
        ("post", "/api/chat"),
        ("get", "/api/conversations"),
        ("get", f"/api/conversations/{uuid.uuid4()}"),
    ],
)
def test_chat_endpoints_require_login(client, method, path):
    response = client.request(method, path, json={"message": "hi"})
    assert response.status_code == 401


def test_users_cannot_see_each_others_conversations(client, send, create_user, login):
    alice_conversation = send("Alice's private question").json()["conversation_id"]

    create_user("bob@example.com")
    bob = login("bob@example.com")

    # Bob's list does not include Alice's conversation...
    assert client.get("/api/conversations", headers=bob).json() == []
    # ...he cannot open it (404, not 403, so he cannot even tell it exists)...
    assert client.get(f"/api/conversations/{alice_conversation}", headers=bob).status_code == 404
    # ...and he cannot write into it.
    assert send("Bob sneaking in", alice_conversation, headers=bob).status_code == 404
