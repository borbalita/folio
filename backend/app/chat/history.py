"""The thread's earlier turns, as model messages for the next turn."""

from __future__ import annotations

import uuid
from itertools import pairwise
from typing import Any

from pydantic_ai import ModelRequest, ModelResponse
from pydantic_ai.messages import ModelMessage, TextPart, UserPromptPart

from app.chat.messages import message_text
from app.config import settings
from app.database import chats


def load_history(thread_id: uuid.UUID) -> list[ModelMessage]:
    """The last `chat_history_turns` stored pairs, oldest first. Call before saving the turn.

    Text only: tool calls and citation parts are left out, so the model sees what the
    owner saw and must search again to cite.
    """
    turns = settings.chat_history_turns
    if turns == 0:
        return []
    pairs = _pairs(chats.list_messages(thread_id))[-turns:]
    history: list[ModelMessage] = []
    for question, answer in pairs:
        history.append(ModelRequest(parts=[UserPromptPart(question)]))
        history.append(ModelResponse(parts=[TextPart(answer)]))
    return history


def _pairs(rows: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Each user row with the assistant row right after it (turns are saved in pairs)."""
    pairs: list[tuple[str, str]] = []
    for question, answer in pairwise(rows):
        if question["role"] == "user" and answer["role"] == "assistant":
            pairs.append(
                (message_text(question["message"]), message_text(answer["message"]))
            )
    return pairs
