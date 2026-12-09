"""End-to-end RAG in the chat: upload a policy, ask questions, check what the
LLM receives and which sources are returned (fake LLM + fake embedder)."""

from pathlib import Path

import pytest

from app.models.user import UserRole
from app.rag.embeddings import EmbeddingError

FIXTURE_PDF = (Path(__file__).parent / "fixtures" / "policy_fixture.pdf").read_bytes()


@pytest.fixture()
def policy_uploaded(client, create_user, login):
    create_user("hr@example.com", role=UserRole.HR)
    response = client.post(
        "/api/documents",
        headers=login("hr@example.com"),
        files={"file": ("policy.pdf", FIXTURE_PDF, "application/pdf")},
        data={"title": "Test Policy"},
    )
    assert response.status_code == 201
    return response.json()


def ask(client, headers, question, conversation_id=None):
    payload = {"message": question, "conversation_id": conversation_id}
    return client.post("/api/chat", json=payload, headers=headers)


def test_relevant_excerpts_are_sent_to_the_llm(client, auth_headers, fake_llm, policy_uploaded):
    ask(client, auth_headers, "How many days of annual leave per year?")

    final_message = fake_llm.calls[-1][-1]["content"]
    assert "[1] Test Policy, page 1:" in final_message
    assert "18 days of annual leave" in final_message
    assert "Question: How many days of annual leave per year?" in final_message


def test_reply_includes_sources(client, auth_headers, policy_uploaded):
    body = ask(client, auth_headers, "How many days of annual leave per year?").json()

    sources = body["assistant_message"]["sources"]
    assert sources[0] == {"document_id": policy_uploaded["id"], "title": "Test Policy", "page": 1}


def test_sources_are_saved_with_the_conversation(client, auth_headers, policy_uploaded):
    conversation_id = ask(client, auth_headers, "annual leave days per year")
    conversation_id = conversation_id.json()["conversation_id"]

    messages = client.get(f"/api/conversations/{conversation_id}", headers=auth_headers).json()[
        "messages"
    ]
    assert messages[0]["sources"] is None  # the user's message
    assert messages[1]["sources"][0]["title"] == "Test Policy"


def test_only_cited_sources_are_shown(client, auth_headers, fake_llm, policy_uploaded):
    # Question matching BOTH pages, and an LLM that cites only excerpt [2].
    fake_llm.generate = lambda messages: "Per the policy, employees work from home [2]."

    body = ask(client, auth_headers, "employees annual leave work from home days per week").json()

    assert len(body["assistant_message"]["sources"]) == 1


def test_full_width_bracket_citations_are_recognised(client, auth_headers, fake_llm, policy_uploaded):
    # Some models (e.g. gpt-oss) cite as 【2】 instead of [2].
    fake_llm.generate = lambda messages: "Employees may work from home two days【2】."

    body = ask(client, auth_headers, "employees annual leave work from home days per week").json()

    assert len(body["assistant_message"]["sources"]) == 1


def test_unrelated_question_gets_no_excerpts(client, auth_headers, fake_llm, policy_uploaded):
    body = ask(client, auth_headers, "Recommend a good pizza recipe").json()

    final_message = fake_llm.calls[-1][-1]["content"]
    assert final_message == "Recommend a good pizza recipe"  # sent as-is, no excerpts
    assert body["assistant_message"]["sources"] is None


def test_no_documents_means_no_embedding_call(client, auth_headers, fake_embedder):
    ask(client, auth_headers, "What is the leave policy?")

    assert fake_embedder.calls == 0  # empty index: retrieval is skipped entirely


def test_embedding_failure_returns_503_and_saves_nothing(
    client, auth_headers, fake_embedder, policy_uploaded
):
    fake_embedder.error = EmbeddingError()

    response = ask(client, auth_headers, "annual leave?")

    assert response.status_code == 503
    assert client.get("/api/conversations", headers=auth_headers).json() == []


def test_history_stores_the_original_question_not_the_excerpts(
    client, auth_headers, fake_llm, policy_uploaded
):
    conversation_id = ask(client, auth_headers, "annual leave days per year").json()[
        "conversation_id"
    ]

    ask(client, auth_headers, "thanks", conversation_id)

    history_user_turn = fake_llm.calls[-1][1]
    assert history_user_turn == {"role": "user", "content": "annual leave days per year"}


def test_history_respects_character_budget(client, auth_headers, fake_llm, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "llm_max_history_chars", 50)
    conversation_id = ask(client, auth_headers, "a" * 40).json()["conversation_id"]

    ask(client, auth_headers, "next", conversation_id)

    # The 40-char question fits, but adding its 46-char echo reply would not:
    # only the newest messages that fit the budget are kept.
    sent = fake_llm.calls[-1]
    assert [m["content"] for m in sent[1:]] == ["Echo: " + "a" * 40, "next"]
