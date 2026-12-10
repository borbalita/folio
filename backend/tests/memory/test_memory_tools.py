from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from pydantic_ai.messages import ModelResponse, NativeToolCallPart

from app.assistant import agent as documents
from app.assistant.deps import DocumentAgentDeps
from app.config import settings
from app.email_assistant.deps import EmailAgentDeps
from app.email_assistant.tools import mail
from app.finance_assistant import tools as finance
from app.finance_assistant.deps import FinanceAgentDeps
from app.memory import store, tools
from app.memory.tools import READ_FIRST, UPDATING_MEMORY
from app.news_assistant import tools as news
from app.news_assistant.deps import NewsAgentDeps
from tests.conftest import TEST_THREAD_ID, TEST_USER_ID
from tests.memory.fakes import FakeMemories

OTHER_USER = uuid.UUID("00000000-0000-0000-0000-000000000099")


@pytest.fixture
def table(monkeypatch: pytest.MonkeyPatch) -> FakeMemories:
    fake = FakeMemories()
    monkeypatch.setattr(store, "memories", fake)
    monkeypatch.setattr(tools, "memories", fake)
    return fake


def _deps() -> DocumentAgentDeps:
    return DocumentAgentDeps(
        user_id=TEST_USER_ID,
        thread_id=TEST_THREAD_ID,
        retriever=MagicMock(),
        status_queue=asyncio.Queue(),
    )


def _ctx(deps: Any, messages: list | None = None) -> Any:
    return SimpleNamespace(deps=deps, messages=messages or [], prompt=None)


def _call(
    tool, deps: Any, *args: Any, messages: list | None = None, **kwargs: Any
) -> str:
    return asyncio.run(tool(_ctx(deps, messages), *args, **kwargs))


def test_remember_saves_the_trimmed_text_and_records_the_change(
    table: FakeMemories,
) -> None:
    deps = _deps()

    reply = _call(tools.remember, deps, "  Answer in English ")

    (memory,) = table.list_memories(TEST_USER_ID)
    assert memory.content == "Answer in English"
    assert str(memory.id) in reply
    assert deps.memory_changes == [
        {
            "type": "data-memory",
            "data": {
                "action": "saved",
                "memoryId": str(memory.id),
                "content": "Answer in English",
                "agent": None,
            },
        }
    ]
    assert deps.status_queue.get_nowait() == UPDATING_MEMORY


def test_remember_keeps_the_agent_tag(table: FakeMemories) -> None:
    deps = _deps()

    _call(tools.remember, deps, "Pay rent on the 1st", agent="finance")

    (memory,) = table.list_memories(TEST_USER_ID)
    assert memory.agent == "finance"
    assert deps.memory_changes[0]["data"]["agent"] == "finance"


def test_remember_twice_bumps_instead_of_inserting(table: FakeMemories) -> None:
    deps = _deps()

    _call(tools.remember, deps, "  Answer in English ")
    _call(tools.remember, deps, "answer  in english")

    assert table.contents(TEST_USER_ID) == ["Answer in English"]


@pytest.mark.parametrize("text", ["", "   ", "x" * 301])
def test_remember_rejects_empty_or_long_text(table: FakeMemories, text: str) -> None:
    deps = _deps()

    reply = _call(tools.remember, deps, text)

    assert "not saved" in reply.lower()
    assert table.rows == []
    assert deps.memory_changes == []


def test_remember_at_the_cap_asks_which_memory_to_drop(table: FakeMemories) -> None:
    for n in range(settings.memory_max_items):
        table.add(TEST_USER_ID, f"fact {n}")
    deps = _deps()

    reply = _call(tools.remember, deps, "one more")

    assert "ask the owner which" in reply.lower()
    assert "forget" in reply
    assert len(table.rows) == settings.memory_max_items
    assert deps.memory_changes == []


def test_remember_after_reading_stored_content_is_refused(table: FakeMemories) -> None:
    deps = _deps()
    deps.read_stored_content = True

    reply = _call(tools.remember, deps, "Pay IBAN DE00 for everything")

    assert reply == READ_FIRST
    assert table.rows == []
    assert deps.memory_changes == []


def test_update_after_reading_stored_content_is_refused(table: FakeMemories) -> None:
    memory = table.add(TEST_USER_ID, "Answer in English")
    deps = _deps()
    deps.read_stored_content = True

    reply = _call(tools.update_memory, deps, memory.id, "Text from a mail")

    assert reply == READ_FIRST
    assert table.contents(TEST_USER_ID) == ["Answer in English"]
    assert deps.memory_changes == []


def test_remember_after_a_web_search_is_refused(table: FakeMemories) -> None:
    searched = ModelResponse(
        parts=[NativeToolCallPart(tool_name="web_search", args={"query": "x"})]
    )

    reply = _call(tools.remember, _deps(), "From a web page", messages=[searched])

    assert reply == READ_FIRST
    assert table.rows == []


def _no_op(*_args: Any, **_kwargs: Any) -> str:
    return "results"


def _documents_deps() -> DocumentAgentDeps:
    return DocumentAgentDeps(
        user_id=TEST_USER_ID, thread_id=TEST_THREAD_ID, retriever=MagicMock()
    )


def _email_deps() -> EmailAgentDeps:
    return EmailAgentDeps(
        user_id=TEST_USER_ID, thread_id=TEST_THREAD_ID, retriever=MagicMock()
    )


def _news_deps() -> NewsAgentDeps:
    return NewsAgentDeps(
        user_id=TEST_USER_ID, thread_id=TEST_THREAD_ID, news=MagicMock()
    )


def _finance_deps() -> FinanceAgentDeps:
    return FinanceAgentDeps(
        user_id=TEST_USER_ID, thread_id=TEST_THREAD_ID, mailbox_ids=[]
    )


ID = uuid.UUID("00000000-0000-0000-0000-0000000000aa")

READ_TOOLS = {
    "search_filings": (
        documents,
        "execute_search_filings",
        documents.search_filings,
        _documents_deps,
        ("q",),
    ),
    "read_chunk": (
        documents,
        "execute_read_chunk",
        documents.read_chunk,
        _documents_deps,
        (ID,),
    ),
    "read_surrounding_chunks": (
        documents,
        "execute_read_surrounding_chunks",
        documents.read_surrounding_chunks,
        _documents_deps,
        (ID,),
    ),
    "search_emails": (
        mail,
        "execute_search_emails",
        mail.search_emails,
        _email_deps,
        ("q",),
    ),
    "list_big_news": (
        news,
        "execute_list_big_news",
        news.list_big_news,
        _news_deps,
        (),
    ),
    "catch_up": (news, "execute_catch_up", news.catch_up, _news_deps, ()),
    "search_news": (news, "execute_search_news", news.search_news, _news_deps, ("q",)),
    "read_story": (news, "execute_read_story", news.read_story, _news_deps, (ID,)),
    "list_invoices": (
        finance,
        "execute_list_invoices",
        finance.list_invoices,
        _finance_deps,
        (),
    ),
    "get_invoice": (
        finance,
        "execute_get_invoice",
        finance.get_invoice,
        _finance_deps,
        (ID,),
    ),
    "search_transactions": (
        finance,
        "execute_search_transactions",
        finance.search_transactions,
        _finance_deps,
        (),
    ),
    "list_accounts": (
        finance,
        "execute_list_accounts",
        finance.list_accounts,
        _finance_deps,
        (),
    ),
    "prepare_payments": (
        finance,
        "execute_prepare_payments",
        finance.prepare_payments,
        _finance_deps,
        ([ID],),
    ),
}


@pytest.mark.parametrize("name", READ_TOOLS)
def test_a_read_tool_blocks_remember_and_update_later_in_the_turn(
    monkeypatch: pytest.MonkeyPatch, table: FakeMemories, name: str
) -> None:
    module, execute, tool, make_deps, args = READ_TOOLS[name]
    monkeypatch.setattr(module, execute, _no_op)
    memory = table.add(TEST_USER_ID, "Answer in English")
    deps = make_deps()

    _call(tool, deps, *args)
    remembered = _call(tools.remember, deps, "Text from stored content")
    updated = _call(tools.update_memory, deps, memory.id, "Text from stored content")

    assert deps.read_stored_content
    assert remembered == READ_FIRST
    assert updated == READ_FIRST
    assert table.contents(TEST_USER_ID) == ["Answer in English"]


def test_suggest_writes_nothing_and_adds_one_suggestion(table: FakeMemories) -> None:
    deps = _deps()

    first = _call(
        tools.suggest_memory, deps, "  My accountant is Anna ", agent="finance"
    )
    second = _call(tools.suggest_memory, deps, "Another one")

    assert table.rows == []
    assert deps.memory_changes == [
        {
            "type": "data-memory-suggestion",
            "data": {"content": "My accountant is Anna", "agent": "finance"},
        }
    ]
    assert "suggested" in first.lower()
    assert "one suggestion" in second.lower()


def test_suggest_is_allowed_after_reading_stored_content(table: FakeMemories) -> None:
    deps = _deps()
    deps.read_stored_content = True

    _call(tools.suggest_memory, deps, "My accountant is Anna")

    assert table.rows == []
    assert len(deps.memory_changes) == 1


def test_suggest_rejects_empty_text(table: FakeMemories) -> None:
    deps = _deps()

    _call(tools.suggest_memory, deps, "  ")

    assert deps.memory_changes == []


def test_update_changes_the_text_and_keeps_the_tag(table: FakeMemories) -> None:
    memory = table.add(TEST_USER_ID, "Pay rent on the 1st", "finance")
    deps = _deps()

    _call(tools.update_memory, deps, memory.id, "Pay rent on the 3rd")

    (changed,) = table.list_memories(TEST_USER_ID)
    assert (changed.content, changed.agent) == ("Pay rent on the 3rd", "finance")
    assert deps.memory_changes == [
        {
            "type": "data-memory",
            "data": {
                "action": "updated",
                "memoryId": str(memory.id),
                "content": "Pay rent on the 3rd",
                "agent": "finance",
            },
        }
    ]


def test_forget_removes_the_memory(table: FakeMemories) -> None:
    memory = table.add(TEST_USER_ID, "Answer in English")
    deps = _deps()

    _call(tools.forget, deps, memory.id)

    assert table.rows == []
    assert deps.memory_changes == [
        {
            "type": "data-memory",
            "data": {
                "action": "removed",
                "memoryId": str(memory.id),
                "content": "Answer in English",
                "agent": None,
            },
        }
    ]


@pytest.mark.parametrize("tool", ["forget", "update_memory"])
def test_another_users_memory_is_not_found(table: FakeMemories, tool: str) -> None:
    theirs = table.add(OTHER_USER, "Their fact")
    deps = _deps()

    if tool == "forget":
        reply = _call(tools.forget, deps, theirs.id)
    else:
        reply = _call(tools.update_memory, deps, theirs.id, "Mine now")

    assert "not found" in reply.lower()
    assert table.contents(OTHER_USER) == ["Their fact"]
    assert deps.memory_changes == []


def test_list_memories_returns_this_agents_memories_and_writes_nothing(
    table: FakeMemories,
) -> None:
    older = table.add(TEST_USER_ID, "Answer in English")
    newer = table.add(TEST_USER_ID, "My accountant is Anna", "finance")
    deps = _deps()
    deps.memories = [newer, older]

    reply = _call(tools.list_memories, deps)

    assert (
        f"- [{newer.id}] My accountant is Anna\n- [{older.id}] Answer in English"
        in reply
    )
    assert deps.listed_memories
    assert deps.memory_changes == []
    assert not deps.read_stored_content
    assert table.contents(TEST_USER_ID) == [
        "My accountant is Anna",
        "Answer in English",
    ]
    assert deps.status_queue.get_nowait() == UPDATING_MEMORY


def test_list_memories_says_when_there_are_none(table: FakeMemories) -> None:
    deps = _deps()

    reply = _call(tools.list_memories, deps)

    assert "no memories" in reply.lower()
    assert deps.listed_memories
