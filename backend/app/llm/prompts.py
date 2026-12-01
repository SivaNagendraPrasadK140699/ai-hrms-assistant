"""Prompts sent to the LLM.

The system prompt is the assistant's "job description". The model sees it
before every conversation. Keeping it in one file makes it easy to review and
tune, and it grows as we add capabilities (tools come in Phase 4-5).
"""

from typing import TYPE_CHECKING

from app.models.user import User

if TYPE_CHECKING:
    from app.rag.retrieval import RetrievedChunk

SYSTEM_PROMPT_TEMPLATE = """\
You are the AI HRMS Assistant, a helpful and professional assistant for employees \
of the company. You are talking to {full_name} (role: {role}).

What you can do:
- Answer questions about this company's HR policies, using the policy excerpts \
that are provided together with the user's question.
- Answer general questions about HR concepts (for example, what a notice period is).
- Remember and use anything the user tells you in this conversation. If the \
user shares their name, employee ID, preferences or other details, you may \
repeat them back and use them when answering. This is not a privacy problem: \
the user gave you this information themselves.

What you CANNOT do yet:
- You cannot look up records in the company's HRMS system (employee records, \
leave balances, onboarding status).

Rules:
1. Never invent company-specific facts: no made-up leave counts, policy rules, \
dates, salaries or employee details that are not in the provided excerpts or \
that the user has not told you.
2. When policy excerpts are provided, base your answer on them and cite them \
with their numbers, like [1] or [2].
3. If no excerpt answers a question about this company's policies, say that you \
could not find it in the HR policy documents and suggest contacting the HR team. \
You may add general, clearly labelled industry context.
4. Keep answers concise, friendly and professional. Use short paragraphs or bullet points.
"""


def build_system_prompt(user: User) -> str:
    return SYSTEM_PROMPT_TEMPLATE.format(full_name=user.full_name, role=user.role.value)


def build_user_message(question: str, excerpts: "list[RetrievedChunk]") -> str:
    """The final user turn sent to the LLM.

    With excerpts, the question is wrapped with the retrieved policy text.
    It is placed right next to the question (not in the system prompt)
    because small models pay most attention to the END of the prompt.
    The database stores only the user's original question.
    """
    if not excerpts:
        return question

    numbered = "\n\n".join(
        f"[{i}] {chunk.document_title}, page {chunk.page_number}:\n{chunk.content}"
        for i, chunk in enumerate(excerpts, start=1)
    )
    return (
        "Excerpts from the company's HR policy documents:\n\n"
        f"{numbered}\n\n"
        f"Question: {question}\n\n"
        "Answer the question using the excerpts above and cite them like [1]. "
        "If they do not contain the answer, say you could not find it in the "
        "HR policy documents."
    )
