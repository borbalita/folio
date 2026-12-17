"""Per-turn dependencies for the finance agent."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from app.database.memories import Memory


@dataclass
class FinanceAgentDeps:
    user_id: UUID
    thread_id: UUID
    mailbox_ids: list[UUID]
    # Ids a card may show this turn: only what a tool returned.
    seen_invoice_ids: set[UUID] = field(default_factory=set)
    seen_draft_ids: set[UUID] = field(default_factory=set)
    status_queue: asyncio.Queue[str | None] | None = None
    # The owner's memories for this agent, and this turn's changes and suggestions.
    memories: list[Memory] = field(default_factory=list)
    memory_changes: list[dict[str, Any]] = field(default_factory=list)
    # Set by every tool that reads stored content; remember is refused after it.
    read_stored_content: bool = False
    # list_memories ran; an uncited answer about memories passes grounding.
    listed_memories: bool = False
