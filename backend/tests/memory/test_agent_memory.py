"""Every agent has the memory tools and sees the memories meant for it."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable
from contextlib import ExitStack
from unittest.mock import MagicMock

import pytest
from pydantic_ai import ModelResponse, ToolCallPart
from pydantic_ai.messages import ModelMessage, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.assistant import agent as documents
from app.auth.dependencies import CurrentUser
from app.chat.orchestrator import run_turn
from app.database import chats, mailboxes
from app.email_assistant import agent as email
from app.finance_assistant import agent as finance
from app.memory.tools import MEMORY_HEADER
from app.news_assistant import agent as news
from tests.conftest import TEST_THREAD_ID, TEST_USER_ID
from tests.memory.fakes import FakeMemories

USER = CurrentUser(id=TEST_USER_ID, email="test@example.com")
MEMORY_TOOLS = {
    "remember",
    "update_memory",
    "forget",
    "suggest_memory",
    "list_memories",
}

AGENTS = {
    "documents": (
        [documents.get_agent],
        {"answer": "ok", "insufficient_evidence": True},
    ),
    "email": ([email.get_agent], {"answer": "ok", "insufficient_evidence": True}),
    "news": (
        [
            lambda: news.get_agent(web_search=True),
            lambda: news.get_agent(web_search=False),
        ],
        {"answer": "ok", "insufficient_evidence": True},
    ),
    "finance": ([finance.get_agent], {"answer": "ok", "cards": []}),
}


def _turn(
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    table: FakeMemories,
    model: Callable[[list[ModelMessage], AgentInfo], ModelResponse] | None = None,
) -> list[AgentInfo]:
    get_agents, output = AGENTS[name]
    infos: list[AgentInfo] = []

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        infos.append(info)
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, output)])

    monkeypatch.setattr(
        chats,
        "get_thread_for_user",
        lambda *_a, **_k: {
            "id": str(TEST_THREAD_ID),
            "title": "Existing",
            "agent": name,
        },
    )
    monkeypatch.setattr(chats, "ensure_user", lambda *_a, **_k: None)
    monkeypatch.setattr(chats, "list_messages", lambda thread_id: [])
    monkeypatch.setattr(
        chats,
        "append_messages",
        MagicMock(return_value=[{"id": str(uuid.uuid4())}] * 2),
    )
    monkeypatch.setattr(mailboxes, "invoice_mailbox_ids", lambda user_id: [])
    monkeypatch.setattr("app.chat.orchestrator.list_memories", table.list_memories)

    async def go() -> None:
        with ExitStack() as stack:
            for get_agent in get_agents:
                stack.enter_context(
                    get_agent().override(model=FunctionModel(model or respond))
                )
            async for _ in run_turn(
                USER, TEST_THREAD_ID, [{"role": "user", "content": "hello"}]
            ):
                pass

    asyncio.run(go())
    return infos


@pytest.mark.parametrize("name", AGENTS)
def test_every_agent_has_the_memory_tools(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    (info,) = _turn(monkeypatch, name, FakeMemories())

    assert MEMORY_TOOLS <= {tool.name for tool in info.function_tools}


def _shared_then_finance() -> tuple[FakeMemories, str, str]:
    table = FakeMemories()
    shared = table.add(TEST_USER_ID, "Answer in English")
    tagged = table.add(TEST_USER_ID, "My accountant is Anna", "finance")
    table.add(uuid.UUID("00000000-0000-0000-0000-000000000099"), "Someone else's fact")
    return (
        table,
        f"- [{shared.id}] Answer in English",
        f"- [{tagged.id}] My accountant is Anna",
    )


def test_an_email_turn_sees_only_shared_memories(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    table, shared, _ = _shared_then_finance()

    (info,) = _turn(monkeypatch, "email", table)

    instructions = info.instructions or ""
    assert f"{MEMORY_HEADER}\n{shared}" in instructions
    assert "My accountant is Anna" not in instructions
    assert "Someone else's fact" not in instructions


def test_a_finance_turn_sees_both_newest_first(monkeypatch: pytest.MonkeyPatch) -> None:
    table, shared, tagged = _shared_then_finance()

    (info,) = _turn(monkeypatch, "finance", table)

    assert f"{MEMORY_HEADER}\n{tagged}\n{shared}" in (info.instructions or "")


def test_list_memories_returns_only_the_memories_for_this_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    table, shared, tagged = _shared_then_finance()
    returns: dict[str, str] = {}

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        results = [
            part
            for message in messages
            for part in message.parts
            if isinstance(part, ToolReturnPart)
        ]
        if not results:
            return ModelResponse(parts=[ToolCallPart("list_memories", {})])
        returns[name] = str(results[0].content)
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, output)])

    for name in ("email", "finance"):
        _, output = AGENTS[name]
        _turn(monkeypatch, name, table, respond)

    assert shared in returns["email"]
    assert "My accountant is Anna" not in returns["email"]
    assert f"{tagged}\n{shared}" in returns["finance"]
    assert "Someone else's fact" not in returns["finance"]
    assert len(table.rows) == 3


@pytest.mark.parametrize("name", AGENTS)
def test_no_memories_means_no_memory_block(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    (info,) = _turn(monkeypatch, name, FakeMemories())

    assert MEMORY_HEADER not in (info.instructions or "")
    # The static instructions mention memory tools; only the block itself is absent.
    assert "remember" in (info.instructions or "")
