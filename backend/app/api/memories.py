"""The current user's long-term memories, for the /memories page and suggestion cards."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.auth.dependencies import CurrentUser, get_current_user
from app.database import memories
from app.database.memories import Memory
from app.memory import store
from app.memory.store import KEEP, MemoryAgent, MemoryRejected

router = APIRouter(prefix="/memories", tags=["memories"])


class MemoryOut(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: uuid.UUID
    content: str
    agent: MemoryAgent | None
    created_at: datetime
    updated_at: datetime


class MemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str
    agent: MemoryAgent | None


class MemoryEdit(BaseModel):
    """Only the fields sent change; agent null means all agents."""

    model_config = ConfigDict(extra="forbid")

    content: str | None = None
    agent: MemoryAgent | None = None


def _out(memory: Memory) -> MemoryOut:
    return MemoryOut.model_validate(memory, from_attributes=True)


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")


@router.get("", response_model=list[MemoryOut], response_model_by_alias=True)
async def list_memories(
    user: Annotated[CurrentUser, Depends(get_current_user)],
) -> list[MemoryOut]:
    rows = await asyncio.to_thread(memories.list_memories, user.id)
    return [_out(memory) for memory in rows]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=MemoryOut,
    response_model_by_alias=True,
)
async def create_memory(
    body: MemoryCreate,
    user: Annotated[CurrentUser, Depends(get_current_user)],
) -> MemoryOut:
    try:
        memory, _ = await asyncio.to_thread(
            store.save_memory, user.id, body.content, body.agent, None
        )
    except MemoryRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    return _out(memory)


@router.patch("/{memory_id}", response_model=MemoryOut, response_model_by_alias=True)
async def edit_memory(
    memory_id: uuid.UUID,
    body: MemoryEdit,
    user: Annotated[CurrentUser, Depends(get_current_user)],
) -> MemoryOut:
    sent = body.model_fields_set
    if "content" in sent and body.content is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The memory text is empty.")
    try:
        memory = await asyncio.to_thread(
            store.change_memory,
            user.id,
            memory_id,
            content=body.content if "content" in sent else KEEP,
            agent=body.agent if "agent" in sent else KEEP,
        )
    except MemoryRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    if memory is None:
        raise _not_found()
    return _out(memory)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(
    memory_id: uuid.UUID,
    user: Annotated[CurrentUser, Depends(get_current_user)],
) -> Response:
    if await asyncio.to_thread(memories.delete_memory, user.id, memory_id) is None:
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
