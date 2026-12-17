"""PydanticAI email agent. Search is scoped to the user's active mailboxes."""

from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage

from app.chat_model import chat_model
from app.config import settings
from app.email_assistant.deps import EmailAgentDeps
from app.email_assistant.outputs import EmailAnswer, EmailTurnResult
from app.email_assistant.tools import mail
from app.memory.tools import register_memory_tools

INSTRUCTIONS_PATH = Path(__file__).with_name("instructions.md")


def email_prompt(user_text: str, today: date | None = None) -> str:
    today = today or datetime.now(ZoneInfo(settings.email_timezone)).date()
    return (
        f"Today is {today.isoformat()} in {settings.email_timezone}. "
        "Resolve relative dates from that day.\n\n"
        f"{user_text}"
    )


@lru_cache(maxsize=1)
def get_agent() -> Agent[EmailAgentDeps, EmailAnswer]:
    agent: Agent[EmailAgentDeps, EmailAnswer] = Agent(
        chat_model(),
        deps_type=EmailAgentDeps,
        output_type=EmailAnswer,
        instructions=INSTRUCTIONS_PATH.read_text(encoding="utf-8"),
        name="email-assistant",
    )
    agent.tool(mail.search_emails)
    register_memory_tools(agent)
    return agent


async def run_email_agent(
    prompt: str,
    deps: EmailAgentDeps,
    history: list[ModelMessage] | None = None,
) -> EmailTurnResult:
    run = await get_agent().run(
        email_prompt(prompt), deps=deps, message_history=history
    )
    usage = run.usage
    return EmailTurnResult(
        answer=run.output,
        usage={
            "requests": usage.requests,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "tool_calls": usage.tool_calls,
        },
    )
