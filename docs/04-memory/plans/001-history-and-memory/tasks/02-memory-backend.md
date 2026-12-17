# 001/02 — Memory table, tools and recall

## Goal
Agents can save, update, forget and suggest memories, and every turn sees the memories meant for its agent.

## Scope
- Migration: `user_memories` with `agent` tag, checks, index, RLS (spec Design → Long-term memory).
- `backend/app/database/memories.py` helpers; `backend/app/memory/tools.py` with `remember`, `update_memory`, `forget`, `suggest_memory`, registered on all four agents.
- `deps.read_stored_content` set by every retrieval and finance read tool; `deps.memories`, `deps.memory_changes`.
- Dynamic instructions block; grounding exception for memory-only turns in each grounder.
- `data-memory` and `data-memory-suggestion` stream parts, stored with the assistant message.
- `memory_max_items`, `memory_max_chars` in `config.py`; Langfuse `memory_count`, `memory_changes`.

## Acceptance criteria
- Given "  Answer in English ", when `remember` runs, then "Answer in English" is saved; a second call with "answer  in english" bumps `updated_at` instead of inserting. (test)
- Given empty or 301-character text, when `remember` runs, then it is rejected; given 50 memories, then it returns the ask-which-to-drop message. (test)
- Given a retrieval or finance read tool ran this turn, when `remember` or `update_memory` runs, then it is refused and nothing is written. (test)
- Given `suggest_memory` runs, when the turn ends, then nothing is written and one `data-memory-suggestion` part is streamed and stored. (test)
- Given another user's memory id, when `forget` or `update_memory` runs, then "not found" and nothing changes. (test)
- Given a shared memory and one tagged `finance`, when an email turn runs, then only the shared one is in its instructions; in a finance turn, both, newest first. (test)
- Given no memories, when a turn runs, then no memory block is in the instructions. (test)
- Given an uncited reply, when the turn changed a memory, then it passes grounding; when it did not, then it is refused as before. (test)
- Given a log line or Langfuse span from a memory turn, when inspected, then it has no memory text. (test)
- Given `list_memories` ran this turn, when the reply has no citations and `insufficient_evidence` false, then it passes grounding. (test)
- Given a shared memory, one tagged `finance` and another user's, when `list_memories` runs in an email turn, then it returns only the shared one; in a finance turn, both, newest first. (test)
- Given `list_memories` runs, when the turn ends, then nothing is written and no `data-memory` part is streamed or stored. (test)

## Dependencies
None.

## Notes
- Implementation plan: [02-memory-backend.plan.md](02-memory-backend.plan.md)

## Verified

2026-12-10, on `feat/memory` (no PR yet). All (test) criteria, including the `list_memories` ones added after browser QA, are covered in the memory test files; `uv run pytest -m "not integration"` passes (1326) and `ruff check` is clean. Migration `3263bd954c94` applied to the test project.
