"""The owner's long-term memories. Every query is scoped to one user."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select, update

from app.database.engine import get_session
from app.database.models.memory import UserMemory


@dataclass(frozen=True, slots=True)
class Memory:
    id: uuid.UUID
    content: str
    agent: str | None
    created_at: datetime
    updated_at: datetime


def _memory(row: UserMemory) -> Memory:
    return Memory(
        id=row.id,
        content=row.content,
        agent=row.agent,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_memories(user_id: uuid.UUID, agent: str | None = None) -> list[Memory]:
    """Newest first. With an agent: the shared memories and the ones tagged for it."""
    query = select(UserMemory).where(UserMemory.user_id == user_id)
    if agent is not None:
        query = query.where(or_(UserMemory.agent.is_(None), UserMemory.agent == agent))
    query = query.order_by(UserMemory.updated_at.desc())
    with get_session() as session:
        return [_memory(row) for row in session.scalars(query).all()]


def insert_memory(
    user_id: uuid.UUID,
    content: str,
    agent: str | None,
    source_thread_id: uuid.UUID | None,
) -> Memory:
    row = UserMemory(
        user_id=user_id, content=content, agent=agent, source_thread_id=source_thread_id
    )
    with get_session() as session:
        session.add(row)
        session.commit()
        session.refresh(row)
        return _memory(row)


def update_memory(
    user_id: uuid.UUID, memory_id: uuid.UUID, values: dict[str, Any]
) -> Memory | None:
    """Set the given columns and bump updated_at; None if the user has no such memory."""
    query = (
        update(UserMemory)
        .where(UserMemory.id == memory_id, UserMemory.user_id == user_id)
        .values(**values, updated_at=func.now())
        .returning(UserMemory)
    )
    with get_session() as session:
        row = session.scalar(query)
        if row is None:
            return None
        session.commit()
        return _memory(row)


def delete_memory(user_id: uuid.UUID, memory_id: uuid.UUID) -> Memory | None:
    """The deleted memory, or None if the user has no such memory."""
    query = (
        delete(UserMemory)
        .where(UserMemory.id == memory_id, UserMemory.user_id == user_id)
        .returning(UserMemory)
    )
    with get_session() as session:
        row = session.scalar(query)
        if row is None:
            return None
        session.commit()
        return _memory(row)
