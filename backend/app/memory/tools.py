"""remember, update_memory, forget, suggest_memory and list_memories, shared by all four agents."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, Protocol

from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import ModelMessage, ModelResponse, NativeToolCallPart

from app.database import memories
from app.database.memories import Memory
from app.memory import store
from app.memory.store import KEEP, MemoryAgent, MemoryLimitReached, MemoryRejected

UPDATING_MEMORY = "Updating memory"
READ_FIRST = "Call remember before reading stored content"
MEMORY_HEADER = "What the owner has asked you to remember:"


class MemoryDeps(Protocol):
    user_id: uuid.UUID
    thread_id: uuid.UUID
    status_queue: asyncio.Queue[str | None] | None
    memories: list[Memory]
    # data-memory and data-memory-suggestion parts, streamed and stored with the reply.
    memory_changes: list[dict[str, Any]]
    read_stored_content: bool
    # list_memories ran: an uncited answer about the owner's memories passes grounding.
    listed_memories: bool


async def _status(deps: MemoryDeps) -> None:
    if deps.status_queue is not None:
        await deps.status_queue.put(UPDATING_MEMORY)


def _read_stored_content(ctx: RunContext[MemoryDeps]) -> bool:
    """A read tool ran, or a native tool (web search) did: its text is not the owner's."""
    return ctx.deps.read_stored_content or _ran_native_tool(ctx.messages)


def _ran_native_tool(messages: list[ModelMessage]) -> bool:
    return any(
        isinstance(part, NativeToolCallPart)
        for message in messages
        if isinstance(message, ModelResponse)
        for part in message.parts
    )


def _record(deps: MemoryDeps, action: str, memory: Memory) -> None:
    deps.memory_changes.append(
        {
            "type": "data-memory",
            "data": {
                "action": action,
                "memoryId": str(memory.id),
                "content": memory.content,
                "agent": memory.agent,
            },
        }
    )


async def remember(
    ctx: RunContext[MemoryDeps], content: str, agent: MemoryAgent | None = None
) -> str:
    """Save something the owner asked you to remember, in their words. agent limits it to one assistant; leave it empty for all."""
    await _status(ctx.deps)
    if _read_stored_content(ctx):
        return READ_FIRST
    try:
        memory, _ = await asyncio.to_thread(
            store.save_memory, ctx.deps.user_id, content, agent, ctx.deps.thread_id
        )
    except MemoryLimitReached as exc:
        return (
            f"Not saved. {exc} Ask the owner which memory to forget, then call forget."
        )
    except MemoryRejected as exc:
        return f"Not saved. {exc}"
    _record(ctx.deps, "saved", memory)
    return f"Saved memory [{memory.id}]."


async def update_memory(
    ctx: RunContext[MemoryDeps],
    memory_id: uuid.UUID,
    content: str,
    agent: MemoryAgent | None = None,
) -> str:
    """Change one memory's text, when the owner asks. agent changes its tag; leave it empty to keep the tag."""
    await _status(ctx.deps)
    if _read_stored_content(ctx):
        return READ_FIRST
    try:
        memory = await asyncio.to_thread(
            store.change_memory,
            ctx.deps.user_id,
            memory_id,
            content=content,
            agent=KEEP if agent is None else agent,
        )
    except MemoryRejected as exc:
        return f"Not saved. {exc}"
    if memory is None:
        return f"Memory {memory_id} not found."
    _record(ctx.deps, "updated", memory)
    return f"Updated memory [{memory.id}]."


async def forget(ctx: RunContext[MemoryDeps], memory_id: uuid.UUID) -> str:
    """Delete one memory, when the owner asks."""
    await _status(ctx.deps)
    memory = await asyncio.to_thread(
        memories.delete_memory, ctx.deps.user_id, memory_id
    )
    if memory is None:
        return f"Memory {memory_id} not found."
    _record(ctx.deps, "removed", memory)
    return f"Forgot memory [{memory.id}]."


async def suggest_memory(
    ctx: RunContext[MemoryDeps], content: str, agent: MemoryAgent | None = None
) -> str:
    """Offer to remember a lasting fact the owner stated in their own words. Saves nothing: the owner clicks Save. At most one per turn."""
    await _status(ctx.deps)
    if any(
        change["type"] == "data-memory-suggestion" for change in ctx.deps.memory_changes
    ):
        return "Not suggested: only one suggestion per turn."
    try:
        text = store.clean_content(content)
    except MemoryRejected as exc:
        return f"Not suggested. {exc}"
    ctx.deps.memory_changes.append(
        {"type": "data-memory-suggestion", "data": {"content": text, "agent": agent}}
    )
    return "Suggested; the owner sees a card to save it."


async def list_memories(ctx: RunContext[MemoryDeps]) -> str:
    """List the owner's memories that you see, newest first. Call it when the owner asks what you remember about them."""
    await _status(ctx.deps)
    ctx.deps.listed_memories = True
    if not ctx.deps.memories:
        return "The owner has no memories saved for you."
    return f"{MEMORY_HEADER}\n{_memory_lines(ctx.deps.memories)}"


def _memory_lines(saved: list[Memory]) -> str:
    return "\n".join(f"- [{memory.id}] {memory.content}" for memory in saved)


def memory_instructions(ctx: RunContext[MemoryDeps]) -> str:
    if not ctx.deps.memories:
        return ""
    return f"{MEMORY_HEADER}\n{_memory_lines(ctx.deps.memories)}"


def register_memory_tools(agent: Agent[Any, Any]) -> None:
    for tool in (remember, update_memory, forget, suggest_memory, list_memories):
        agent.tool(tool)
    agent.instructions(memory_instructions)
