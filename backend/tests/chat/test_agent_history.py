"""Every agent gets the thread's history and still gets its own instructions."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pydantic_ai import ModelRequest, ModelResponse, ToolCallPart
from pydantic_ai.messages import ModelMessage, TextPart, UserPromptPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.assistant import agent as documents
from app.assistant.deps import DocumentAgentDeps
from app.email_assistant import agent as email
from app.email_assistant.deps import EmailAgentDeps
from app.finance_assistant import agent as finance
from app.finance_assistant.deps import FinanceAgentDeps
from app.news_assistant import agent as news
from app.news_assistant.deps import NewsAgentDeps
from tests.conftest import TEST_THREAD_ID, TEST_USER_ID

HISTORY: list[ModelMessage] = [
    ModelRequest(parts=[UserPromptPart("EARLIER QUESTION")]),
    ModelResponse(parts=[TextPart("EARLIER ANSWER")]),
]

CONTEXT_ONLY = "Earlier turns in this thread are context only"


def _run_documents(history: list[ModelMessage]) -> Awaitable[object]:
    deps = DocumentAgentDeps(
        user_id=TEST_USER_ID, thread_id=TEST_THREAD_ID, retriever=MagicMock()
    )
    return documents.run_agent("and 2024?", deps, history)


def _run_email(history: list[ModelMessage]) -> Awaitable[object]:
    deps = EmailAgentDeps(
        user_id=TEST_USER_ID, thread_id=TEST_THREAD_ID, retriever=MagicMock()
    )
    return email.run_email_agent("and 2024?", deps, history)


def _run_news(history: list[ModelMessage]) -> Awaitable[object]:
    deps = NewsAgentDeps(
        user_id=TEST_USER_ID, thread_id=TEST_THREAD_ID, news=MagicMock()
    )
    return news.run_news_agent("and 2024?", deps, history)


def _run_finance(history: list[ModelMessage]) -> Awaitable[object]:
    deps = FinanceAgentDeps(
        user_id=TEST_USER_ID, thread_id=TEST_THREAD_ID, mailbox_ids=[]
    )
    return finance.run_finance_agent("and 2024?", deps, history)


AGENTS: dict[str, tuple[Callable, list, Path, dict]] = {
    "documents": (
        _run_documents,
        [documents.get_agent],
        documents.INSTRUCTIONS_PATH,
        {"answer": "ok", "citations": [], "insufficient_evidence": True},
    ),
    "email": (
        _run_email,
        [email.get_agent],
        email.INSTRUCTIONS_PATH,
        {"answer": "ok", "citations": [], "insufficient_evidence": True},
    ),
    "news": (
        _run_news,
        [
            lambda: news.get_agent(web_search=True),
            lambda: news.get_agent(web_search=False),
        ],
        news.INSTRUCTIONS_PATH,
        {"answer": "ok", "citations": [], "insufficient_evidence": True},
    ),
    "finance": (
        _run_finance,
        [finance.get_agent],
        finance.INSTRUCTIONS_PATH,
        {"answer": "ok", "cards": []},
    ),
}


@pytest.mark.parametrize("name", AGENTS)
def test_history_is_sent_with_the_static_instructions(name: str) -> None:
    run, get_agents, instructions_path, output = AGENTS[name]
    sent: list[list[ModelMessage]] = []
    infos: list[AgentInfo] = []

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        sent.append(list(messages))
        infos.append(info)
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, output)])

    async def go() -> None:
        with ExitStack() as stack:
            for get_agent in get_agents:
                stack.enter_context(get_agent().override(model=FunctionModel(respond)))
            await run(list(HISTORY))

    asyncio.run(go())

    (messages,) = sent
    assert messages[0].parts[0].content == "EARLIER QUESTION"
    assert messages[1].parts[0].content == "EARLIER ANSWER"
    current = messages[-1]
    assert isinstance(current, ModelRequest)
    assert current.parts[-1].content.endswith("and 2024?")
    static = instructions_path.read_text(encoding="utf-8").strip()
    assert static in (infos[0].instructions or "")
    assert CONTEXT_ONLY in static
