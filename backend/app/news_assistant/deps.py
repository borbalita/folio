"""Per-turn dependencies for the news agent."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from app.database.memories import Memory
from app.retrieval.news.retriever import NewsPassage, NewsRetriever


@dataclass
class NewsAgentDeps:
    user_id: UUID
    thread_id: UUID
    news: NewsRetriever
    seen_ids: set[UUID] = field(default_factory=set)
    seen_passages: dict[UUID, NewsPassage] = field(default_factory=dict)
    status_queue: asyncio.Queue[str | None] | None = None
    # The story a thread was opened from, as (email id, position) refs.
    story_items: list[tuple[UUID, int]] = field(default_factory=list)
    story_title: str | None = None
    # Comparison keys of the URLs this turn's web search returned or opened.
    web_urls: set[str] = field(default_factory=set)
    # The owner's memories for this agent, and this turn's changes and suggestions.
    memories: list[Memory] = field(default_factory=list)
    memory_changes: list[dict[str, Any]] = field(default_factory=list)
    # Set by every tool that reads stored content; remember is refused after it.
    read_stored_content: bool = False
    # list_memories ran; an uncited answer about memories passes grounding.
    listed_memories: bool = False

    def remember(self, item_id: UUID, passage: NewsPassage) -> None:
        """Mark an item the model may cite this turn."""
        self.seen_ids.add(item_id)
        self.seen_passages[item_id] = passage
