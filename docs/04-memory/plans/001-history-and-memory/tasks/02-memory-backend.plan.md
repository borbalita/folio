# 001/02 — Memory table, tools and recall: implementation plan

Task: [02-memory-backend.md](02-memory-backend.md). Design: spec [README](../README.md) → Decisions, Design → Long-term memory, Stream parts, Config, Privacy and logging.

## Steps

1. **Config.** `memory_max_items` (50) and `memory_max_chars` (300), both `gt=0`, in `backend/app/config.py`. Test: defaults, zero rejected.
2. **Model and migration.** `UserMemory` in `backend/app/database/models/memory.py`: `id`, `user_id` (FK users, cascade), `content` text with check `char_length(content) BETWEEN 1 AND 300`, `agent` nullable with check in the four agent names, `source_thread_id` (FK chat_threads, set null), `created_at`, `updated_at`; index `ix_user_memories_user_id_updated_at` on `(user_id, updated_at desc)`. The revision is rendered from the model with Alembic's autogenerate renderer (no live database here), RLS enabled by hand and listed in `RLS_TABLES`. Checked with `alembic upgrade --sql` offline.
3. **`backend/app/database/memories.py`.** Thin SQLAlchemy queries returning a frozen `Memory`: `list_memories(user_id, agent=None)` (with an agent: shared plus that agent's, newest first), `insert_memory`, `touch_memory`, `update_memory`, `delete_memory`, every write scoped by `user_id`.
4. **`backend/app/memory/store.py`.** The rules shared by the tools and the later API (task 03): trim, reject empty or over `memory_max_chars` (`MemoryRejected`), dedupe on case- and whitespace-folded text by bumping `updated_at`, the `memory_max_items` cap (`MemoryLimitReached`), user-scoped update and delete returning `None` when not found.
5. **`backend/app/memory/tools.py`.** `remember`, `update_memory`, `forget`, `suggest_memory`, status label "Updating memory". `remember`/`update_memory` are refused while `deps.read_stored_content` is true, or when a native tool (news web search) ran in this run. Each change or suggestion appends its stream part to `deps.memory_changes`; at most one suggestion per turn. `register_memory_tools(agent)` adds the four tools and the dynamic `@agent.instructions` memory block (omitted when `deps.memories` is empty).
6. **Deps and read tools.** `memories`, `memory_changes`, `read_stored_content` on all four deps. Every documents, email, news and finance tool sets `read_stored_content = True`; a news story thread sets it before the run, because the story's newsletter titles are in the prompt.
7. **Orchestrator.** Loads `list_memories(user_id, agent.name)` into `deps.memories`; appends `deps.memory_changes` to the streamed and stored data parts (on a grounding refusal too, since the change already happened); span metadata `memory_count`, `memory_changes`.
8. **Grounding.** `Grounder.validate(..., memory_changed=False)`: no citations and not `insufficient_evidence` passes when the turn changed a memory or suggested one. News passes it through. Finance has no citation check.
9. **Instructions.** Each `instructions.md` gets when to `remember`, `suggest_memory`, `update_memory` and `forget`, and that memories are context, never citations.
10. **Tests first** for every `(test)` criterion: `tests/memory/test_store.py`, `tests/memory/test_tools.py`, `tests/memory/test_agent_memory.py` (FunctionModel: tools registered, memory block filtered and ordered, absent when empty), `tests/database/test_memories.py` (query filters), `tests/grounding/test_grounding.py`, `tests/chat/test_orchestrator.py` (parts streamed and stored, metadata, no memory text in logs or span). An autouse fixture stubs the orchestrator's memory load for existing turn tests.
11. `uv run pytest -m "not integration"`, `uv run ruff check .`, commit.

Out of scope: the API (03), UI, privacy page and demo seed (04).
