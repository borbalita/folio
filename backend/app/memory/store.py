"""Rules for saving and changing memories, shared by the agent tools and the API."""

from __future__ import annotations

import uuid
from enum import Enum
from typing import Any, Literal

from app.config import settings
from app.database import memories
from app.database.memories import Memory

MemoryAgent = Literal["documents", "email", "news", "finance"]


class _Keep(Enum):
    KEEP = "keep"


# Leaves a field as it is in change_memory; None means "all agents" for the tag.
KEEP = _Keep.KEEP


class MemoryRejected(ValueError):
    """The text can't be saved; the message says why and is safe to show the model."""


class MemoryLimitReached(MemoryRejected):
    pass


def clean_content(content: str) -> str:
    text = content.strip()
    if not text:
        raise MemoryRejected("The memory text is empty.")
    if len(text) > settings.memory_max_chars:
        raise MemoryRejected(
            f"The memory text has {len(text)} characters; the limit is "
            f"{settings.memory_max_chars}."
        )
    return text


def _key(content: str) -> str:
    return " ".join(content.split()).casefold()


def save_memory(
    user_id: uuid.UUID,
    content: str,
    agent: MemoryAgent | None,
    source_thread_id: uuid.UUID | None,
) -> tuple[Memory, bool]:
    """The saved memory and whether it is new; the same text again only moves it to the top."""
    text = clean_content(content)
    existing = memories.list_memories(user_id)
    for memory in existing:
        if _key(memory.content) == _key(text):
            bumped = memories.update_memory(user_id, memory.id, {})
            assert bumped is not None
            return bumped, False
    if len(existing) >= settings.memory_max_items:
        raise MemoryLimitReached(
            f"The owner already has {settings.memory_max_items} memories, the most allowed."
        )
    return memories.insert_memory(user_id, text, agent, source_thread_id), True


def change_memory(
    user_id: uuid.UUID,
    memory_id: uuid.UUID,
    *,
    content: str | _Keep = KEEP,
    agent: MemoryAgent | None | _Keep = KEEP,
) -> Memory | None:
    """None when the user has no memory with this id."""
    values: dict[str, Any] = {}
    if content is not KEEP:
        values["content"] = clean_content(content)
    if agent is not KEEP:
        values["agent"] = agent
    return memories.update_memory(user_id, memory_id, values)
