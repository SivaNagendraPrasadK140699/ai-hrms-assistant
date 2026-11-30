import uuid

import pytest

from app.core.config import get_settings
from app.llm.llm_service import LLMTimeoutError, LLMUnavailableError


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


# ---- LLM integration -----------------------------------------------------------


def test_reply_comes_from_the_llm(send, fake_llm):
    body = send("What is a notice period?").json()

    assert body["assistant_message"]["content"] == "Echo: What is a notice period?"
    assert len(fake_llm.calls) == 1


def test_llm_receives_system_prompt_with_user_name(send, fake_llm):
    send("Hello")

    system = fake_llm.calls[0][0]
    assert system["role"] == "system"
    assert "Test User" in system["content"]  # name of the logged-in user
    assert "Never invent" in system["content"]


def test_llm_receives_conversation_history_in_order(send, fake_llm):
    conversation_id = send("My name is Ravi").json()["conversation_id"]

    send("What is my name?", conversation_id)

    sent = fake_llm.calls[-1]
    assert [(m["role"], m["content"]) for m in sent[1:]] == [
        ("user", "My name is Ravi"),
        ("assistant", "Echo: My name is Ravi"),
        ("user", "What is my name?"),
    ]


def test_history_is_limited_to_recent_messages(send, fake_llm, monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_max_history_messages", 2)
    conversation_id = send("one").json()["conversation_id"]
    send("two", conversation_id)

    send("three", conversation_id)

    sent = fake_llm.calls[-1]
    # system + the last 2 stored messages + the new message
    assert [m["content"] for m in sent] == [sent[0]["content"], "two", "Echo: two", "three"]


def test_new_conversations_do_not_see_other_conversations(send, fake_llm):
    send("Secret in chat A")

    send("Fresh chat B")

    assert len(fake_llm.calls[-1]) == 2  # just system + new message


@pytest.mark.parametrize(
    "error, status",
    [(LLMUnavailableError(), 503), (LLMTimeoutError(), 504)],
    ids=["unavailable", "timeout"],
)
def test_llm_failure_returns_error_and_saves_nothing(
    client, send, fake_llm, auth_headers, error, status
):
    fake_llm.error = error

    response = send("Will this be saved?")

    assert response.status_code == status
    assert response.json()["detail"] == error.user_message
    assert client.get("/api/conversations", headers=auth_headers).json() == []


def test_llm_failure_in_existing_conversation_keeps_history_intact(
    client, send, fake_llm, auth_headers
):
    conversation_id = send("First").json()["conversation_id"]
    fake_llm.error = LLMUnavailableError()

    assert send("Second", conversation_id).status_code == 503

    messages = client.get(f"/api/conversations/{conversation_id}", headers=auth_headers).json()[
        "messages"
    ]
    assert [m["content"] for m in messages] == ["First", "Echo: First"]
