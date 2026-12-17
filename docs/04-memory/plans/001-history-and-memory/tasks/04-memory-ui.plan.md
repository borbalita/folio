# 001/04 — Memory UI, privacy page and demo: implementation plan

Task: [04-memory-ui.md](04-memory-ui.md). Design: spec [README](../README.md) → Stream parts and UI, Privacy, logging, demo. API contract from task 03.

## Steps

1. **Demo seed, test first.** `tests/demo/test_demo_reset.py`: the reset deletes `user_memories` for the demo user only and adds exactly two `UserMemory` rows for that user, one with `agent=None` and one with `agent="finance"`, flushed last; counts include `memories: 2`. Then `reset_demo` in `backend/app/demo/reset.py` gets the delete and the seed.
2. **API client.** `Memory`, `MemoryAgent` types and `listMemories`, `createMemory`, `updateMemory`, `deleteMemory` in `frontend/src/lib/api.ts`.
3. **Message parts.** `chat-messages.ts`: `memory` and `memory-suggestion` data types on `CopilotUIMessage`, kept by `toUIMessages` when well-formed, and `memoryPartsOf(message)`.
4. **Chat UI.** `components/chat/MemoryNotice.tsx` (muted "Saved to memory: …" / "Updated memory: …" / "Removed from memory: …" line linking to `/memories`) and `components/chat/MemorySuggestion.tsx` (text, agent tag, Save → `api.createMemory`, then "Saved"; Dismiss hides in component state). `MessageList` renders them under the assistant bubble and no longer drops a reply that has only memory parts.
5. **`/memories` page.** `pages/memories/MemoriesPage.tsx` plus `components/memories/MemoryRow.tsx`: list newest first (by `updatedAt`), tag badge "All"/agent title, updated date, inline edit (textarea + native select), delete; empty state "Tell any assistant 'remember that …'". Route under `MeGate` in `App.tsx`.
6. **Sidebar link.** "Memories" link in the footers of `ThreadSidebar` (documents, email, news) and `FinanceLayout`. Phone has no memory and no link.
7. **Privacy page.** Thread history and memories added to section 2 and the OpenAI/Supabase entries; "Last updated: 10 December 2026".
8. **Docs.** `docs/04-memory/overview.md`; docs README points at it.
9. `pnpm exec tsc -b --noEmit`, `pnpm lint`, `uv run pytest -m "not integration"`, commit.
