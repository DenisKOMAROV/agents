from agentic_rag.domain.chat import ChatMessage
from agentic_rag.repository.chat import InMemoryChatRepository


def test_history_returns_messages_in_append_order() -> None:
    repo = InMemoryChatRepository()

    repo.append("c1", ChatMessage(role="user", content="hi"))
    repo.append("c1", ChatMessage(role="assistant", content="hello"))

    assert repo.history("c1") == [
        ChatMessage(role="user", content="hi"),
        ChatMessage(role="assistant", content="hello"),
    ]


def test_conversations_are_isolated_by_id() -> None:
    repo = InMemoryChatRepository()

    repo.append("c1", ChatMessage(role="user", content="one"))
    repo.append("c2", ChatMessage(role="user", content="two"))

    assert repo.history("c1") == [ChatMessage(role="user", content="one")]
    assert repo.history("c2") == [ChatMessage(role="user", content="two")]


def test_history_returns_a_copy() -> None:
    repo = InMemoryChatRepository()
    repo.append("c1", ChatMessage(role="user", content="hi"))

    first = repo.history("c1")
    first.append(ChatMessage(role="assistant", content="injected"))

    assert repo.history("c1") == [ChatMessage(role="user", content="hi")]
