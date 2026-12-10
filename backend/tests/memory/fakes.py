"""An in-memory stand-in for app.database.memories, scoped by user like the real queries."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

from app.database.memories import Memory

START = datetime(2026, 12, 1, tzinfo=UTC)


class FakeMemories:
    def __init__(self) -> None:
        self.rows: list[tuple[uuid.UUID, Memory]] = []
        self._tick = 0

    def _now(self) -> datetime:
        self._tick += 1
        return START + timedelta(minutes=self._tick)

    def add(self, user_id: uuid.UUID, content: str, agent: str | None = None) -> Memory:
        return self.insert_memory(user_id, content, agent, None)

    def list_memories(
        self, user_id: uuid.UUID, agent: str | None = None
    ) -> list[Memory]:
        mine = [
            memory
            for owner, memory in self.rows
            if owner == user_id
            and (agent is None or memory.agent is None or memory.agent == agent)
        ]
        return sorted(mine, key=lambda memory: memory.updated_at, reverse=True)

    def insert_memory(
        self,
        user_id: uuid.UUID,
        content: str,
        agent: str | None,
        source_thread_id: uuid.UUID | None,
    ) -> Memory:
        now = self._now()
        memory = Memory(
            id=uuid.uuid4(),
            content=content,
            agent=agent,
            created_at=now,
            updated_at=now,
        )
        self.rows.append((user_id, memory))
        return memory

    def update_memory(
        self, user_id: uuid.UUID, memory_id: uuid.UUID, values: dict[str, Any]
    ) -> Memory | None:
        for index, (owner, memory) in enumerate(self.rows):
            if owner == user_id and memory.id == memory_id:
                changed = replace(memory, **values, updated_at=self._now())
                self.rows[index] = (owner, changed)
                return changed
        return None

    def delete_memory(self, user_id: uuid.UUID, memory_id: uuid.UUID) -> Memory | None:
        for index, (owner, memory) in enumerate(self.rows):
            if owner == user_id and memory.id == memory_id:
                del self.rows[index]
                return memory
        return None

    def contents(self, user_id: uuid.UUID) -> list[str]:
        return [memory.content for memory in self.list_memories(user_id)]
