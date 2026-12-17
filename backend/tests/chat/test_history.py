from __future__ import annotations

import uuid
from typing import Any

import pytest
from pydantic_ai import ModelRequest, ModelResponse
from pydantic_ai.messages import TextPart, UserPromptPart

from app.chat import history
from app.chat.messages import assistant_message_for_storage
from app.config import settings
from app.database import chats
from tests.conftest import TEST_THREAD_ID


def _user_row(text: str, seq: int) -> dict[str, Any]:
    return {
        "id": str(uuid.uuid4()),
        "role": "user",
        "message": {
            "id": f"u{seq}",
            "role": "user",
            "parts": [{"type": "text", "text": text}],
        },
        "sequenceNumber": seq,
        "createdAt": "2026-12-10T10:00:00Z",
    }


def _assistant_row(
    text: str, seq: int, parts: list[dict] | None = None
) -> dict[str, Any]:
    return {
        "id": str(uuid.uuid4()),
        "role": "assistant",
        "message": assistant_message_for_storage(
            text, usage={"requests": 1}, parts=parts or []
        ),
        "sequenceNumber": seq,
        "createdAt": "2026-12-10T10:00:01Z",
    }


def _pairs(count: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for i in range(count):
        rows.append(_user_row(f"question {i}", 2 * i))
        rows.append(_assistant_row(f"answer {i}", 2 * i + 1))
    return rows


def _texts(messages: list) -> list[str]:
    return [part.content for message in messages for part in message.parts]


def test_rows_become_requests_and_responses_in_order_with_text_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    citation = {
        "type": "data-citation",
        "data": {"chunkId": str(uuid.uuid4()), "citationIndex": 1, "excerpt": "x"},
    }
    rows = [
        _user_row("revenue for AAPL 2023", 0),
        _assistant_row("Revenue was **$383B** [1].", 1, parts=[citation]),
        _user_row("and 2024?", 2),
        _assistant_row("The corpus does not support an answer.", 3),
    ]
    monkeypatch.setattr(chats, "list_messages", lambda thread_id: rows)

    messages = history.load_history(TEST_THREAD_ID)

    assert [type(m) for m in messages] == [
        ModelRequest,
        ModelResponse,
        ModelRequest,
        ModelResponse,
    ]
    assert [type(p) for m in messages for p in m.parts] == [
        UserPromptPart,
        TextPart,
        UserPromptPart,
        TextPart,
    ]
    assert _texts(messages) == [
        "revenue for AAPL 2023",
        "Revenue was **$383B** [1].",
        "and 2024?",
        "The corpus does not support an answer.",
    ]
    assert citation["data"]["chunkId"] not in repr(messages)


def test_a_user_message_stored_as_content_is_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows = [
        {**_user_row("", 0), "message": {"role": "user", "content": "plain"}},
        _assistant_row("reply", 1),
    ]
    monkeypatch.setattr(chats, "list_messages", lambda thread_id: rows)

    assert _texts(history.load_history(TEST_THREAD_ID)) == ["plain", "reply"]


def test_only_the_last_configured_pairs_are_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "chat_history_turns", 10)
    monkeypatch.setattr(chats, "list_messages", lambda thread_id: _pairs(15))

    messages = history.load_history(TEST_THREAD_ID)

    assert len(messages) == 20
    assert _texts(messages)[0] == "question 5"
    assert _texts(messages)[-1] == "answer 14"


def test_zero_turns_turns_history_off_without_a_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "chat_history_turns", 0)

    def no_query(thread_id: uuid.UUID) -> list:
        raise AssertionError("history is off; nothing should be read")

    monkeypatch.setattr(chats, "list_messages", no_query)

    assert history.load_history(TEST_THREAD_ID) == []


def test_an_empty_thread_has_no_history(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chats, "list_messages", lambda thread_id: [])

    assert history.load_history(TEST_THREAD_ID) == []
