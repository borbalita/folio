# 001/03 — Memory API: implementation plan

Task: [03-memory-api.md](03-memory-api.md). Spec: [../README.md](../README.md) (Design → Stream parts and UI → API).

## Files
- Create `backend/app/api/memories.py`: router `/memories`, every route depends on `get_current_user`.
- Modify `backend/app/main.py`: `include_router(memories_router)`.
- Create `backend/tests/api/test_memories_api.py`: uses `authed_client` and `tests/memory/fakes.FakeMemories` patched into `app.memory.store.memories` and `app.api.memories.memories`.

## Shapes
- Response memory: `{id, content, agent, createdAt, updatedAt}` (`agent` null = all agents).
- `GET /memories` → 200 list, newest first (`memories.list_memories(user.id)`).
- `POST /memories` `{content, agent}` → 201; goes through `store.save_memory` (trim, empty/length check, dedupe bump, cap). `MemoryRejected` → 422 with its message. Unknown agent → 422 from the `MemoryAgent` Literal. `extra="forbid"`.
- `PATCH /memories/{id}` `{content?, agent?}` → 200; only sent fields change (`exclude_unset`, `KEEP` otherwise), `agent: null` sets "all". `store.change_memory`; `MemoryRejected` → 422; None → 404.
- `DELETE /memories/{id}` → 204; `memories.delete_memory` None → 404.
- DB calls are sync, run via `asyncio.to_thread`.

## Steps (TDD)
1. Write the tests for the four criteria; run, confirm they fail (404 route missing).
2. Implement router and register it; run tests to green.
3. `uv run pytest -m "not integration"` and `uv run ruff check .` from `backend/`.
4. Commit only the files above plus this plan and the task link.
