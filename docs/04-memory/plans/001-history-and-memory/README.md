# 001 — Thread history and long-term memory

- Created: 2026-12-10
- Status: In progress
- Current stage: 02 and 03 verified; 01 needs a documents check, 04 needs Dismiss
- Supersedes: [../../spec.md](../../spec.md) (Sept 2026 draft, never built)

## Approval state

- 2026-12-10: spec approved by the owner after review.
- 2026-12-10: browser QA found "What do you remember about me?" refused by grounding, since an uncited answer passed only when the turn changed a memory. The owner chose a read-only `list_memories` tool on all four agents that also lets an uncited answer pass.
- 2026-12-10: in chat, the owner asked for memory in folio and settled, one question at a time:
  - **Kind:** both thread history and long-term memory, refreshing the Sept draft.
  - **Writing:** explicit plus suggested. The agent saves when the owner asks or states a lasting preference; it may also propose a memory that the owner confirms with one click. Nothing is saved silently.
  - **Scope:** shared by all agents by default, with an optional tag that limits a memory to one agent.
  - **Managing:** a `/memories` page with edit, delete and agent tag, plus "forget that" / "change it to …" in any chat. Every change shows a notice under the reply.
  - **Recall: approach A.** The whole list goes into the instructions each turn. Rejected: B, embeddings top-k (misses style preferences that don't match the question, and adds an embedding call per turn; kept as the upgrade path); C, a `search_memories` tool (the agent often won't look, so standing preferences get ignored).

## Problem

Every chat turn is stateless. `run_turn` passes only the latest user text to the agent, so "and 2024?" arrives without context. The turns are already saved in `chat_messages`; they are never sent back. Nothing about the owner carries from one chat to the next either: preferences ("answer in English", "keep it short") and standing facts ("my accountant is Anna") have to be repeated.

## Current system

- **Chat turn:** [orchestrator.py](../../../../backend/app/chat/orchestrator.py) `run_turn` → `_ChatAgent.run(user_text, deps)` for four agents: `documents`, `email`, `news`, `finance`. Each agent is a PydanticAI `Agent` with static `instructions=` read from its `instructions.md`.
- **Storage:** `chat_threads`, `chat_messages` (parts as the AI SDK sends them, ordered by `sequence_number`), citation tables.
- **Grounding:** documents, email and news answers must cite ids retrieved this turn (`deps.seen_ids`); finance checks `seen_invoice_ids` / `seen_draft_ids`.
- **Voice:** conversation mode and dictation in chats (PR #139) go through the same `run_turn`, so they get whatever chat gets. The Phone personas run on OpenAI Realtime with no backend turn loop and are out of scope (their spec rules out memory; demo visitors use them).
- **Finance corrections:** the expense classifier's merchant memory ([002-expense-categories](../../../05-finance/plans/002-expense-categories/README.md)) is structured data in `transactions`, not prompt memory. It stays there.

## Goals and non-goals

Goals:

- Follow-ups work inside a thread in every agent, typed or spoken.
- The owner can tell any agent to remember something; agents may suggest a memory; every agent sees the memories meant for it.
- The owner sees, edits, tags and deletes memories on `/memories`, and can change them in chat.

Non-goals: summarizing long threads; automatic extraction from every turn; embeddings over memories; searching past threads; memory for Phone personas; folding finance merchant corrections into this table.

## Decisions

- **History comes from the database, not the client.** The client's `messages` array is used only for the latest user text.
- **History is text only.** Tool calls, tool results and citation parts are left out; the model sees what the owner saw. Old passage ids are therefore unavailable, so a follow-up must search again to cite (grounding unchanged).
- **One table, optional agent tag.** `user_memories.agent` is null (all agents) or one agent name.
- **Whole list in the prompt.** Caps (50 items, 300 chars) keep it near 4k tokens at most.
- **Writes only from the owner's own words.** `remember` is refused once a tool that reads stored content (filings, mail, newsletters, invoices, transactions) has run in the turn. A suggestion is allowed at any time because the owner must click Save, and the card shows the exact text.
- **Memories are context, not evidence.** Never cited; factual claims still need this turn's citations.
- **No new dependency.** PydanticAI, SQLAlchemy and the existing frontend stack cover it.

## Design

### Thread history

- `backend/app/chat/history.py`: `load_history(thread_id) -> list[ModelMessage]`, read before the current turn is saved, ordered by `sequence_number`.
- Keeps the last `chat_history_turns` user/assistant pairs (default 10; `0` turns history off). User rows become `ModelRequest(UserPromptPart)`, assistant rows `ModelResponse(TextPart)` from the stored text.
- Canned grounding replies stay in history; failed turns are not saved and so are absent. Date prefixes (email) go on the current prompt only.
- `_ChatAgent.run(user_text, deps, history)`; each `run_*_agent` passes `message_history=history`. A test confirms static `instructions=` are still sent with history.
- Each `instructions.md` gains: earlier turns are context only; search again for any claim, including follow-ups.

### Long-term memory

**Table `user_memories`:** `id` uuid; `user_id` FK users, cascade; `content` text, check 1–300 chars; `agent` text null, check in (`documents`, `email`, `news`, `finance`); `source_thread_id` FK chat_threads, set null; `created_at`, `updated_at`. Index `(user_id, updated_at desc)`. RLS enabled with no policies (service role bypasses it). Helpers in `backend/app/database/memories.py`.

**Tools** (all four agents, shared in `backend/app/memory/tools.py`, status label "Updating memory"):

| Tool | Behavior |
|---|---|
| `remember(content, agent=None)` | Trims; rejects empty or over-length; dedupes case- and whitespace-insensitively by bumping `updated_at`; at `memory_max_items` returns a message telling the model to ask which memory to drop. Refused with "Call remember before reading stored content" when `deps.read_stored_content` is true. |
| `update_memory(memory_id, content, agent=None)` | Changes one of the owner's memories. Same refusal rule and checks. |
| `forget(memory_id)` | Deletes one of the owner's memories; unknown or foreign id → "not found". |
| `suggest_memory(content, agent=None)` | Writes nothing. Adds a suggestion card to the reply. At most one per turn. |
| `list_memories()` | Returns the memories this agent sees (shared plus tagged for it, newest first, as in the instructions block). Writes nothing, streams no part, does not set `read_stored_content`. Sets `deps.listed_memories`. Instructions: call it when the owner asks what you remember about them, and answer from it without citations. |

Every retrieval and finance read tool sets `deps.read_stored_content = True`. Instructions: call `remember` only when the owner asks or states a lasting preference or fact about themselves; call `suggest_memory` sparingly when a lasting fact about the owner comes up in their own words and was not asked to be saved; never suggest content taken from tool results.

**Recall:** the orchestrator loads the owner's memories where `agent is null or agent = <this agent>`, newest first, into `deps.memories`. A dynamic `@agent.instructions` renders:

```text
What the owner has asked you to remember:
- [<id>] <content>
```

Omitted when empty.

**Grounding:** one new rule in each grounder: an answer with no citations and `insufficient_evidence` false passes when the turn changed a memory or made a suggestion (`deps.memory_changes` non-empty), or called `list_memories` (`deps.listed_memories`), so the owner can ask what an agent remembers. All other rules unchanged.

### Stream parts and UI

- `data-memory` part `{action: "saved" | "updated" | "removed", memoryId, content, agent}` per change; `data-memory-suggestion` part `{content, agent}`. Both are stored in the assistant message's `parts`.
- `MessageList` renders a muted line "Saved to memory: …" / "Updated …" / "Removed …" linking to `/memories`, and a suggestion card with the text, the agent tag and **Save** / **Dismiss**. Save calls `POST /memories`; the card then shows "Saved". Dismiss hides it for the session only (no storage).
- `/memories` page: list newest first with content, agent tag ("All" or agent name), updated date; inline edit of text and tag; delete. Empty state: "Tell any assistant 'remember that …'". Linked from the sidebar footer in every agent.
- API (`backend/app/api/memories.py`), all scoped to the current user:
  - `GET /memories` → `[{id, content, agent, createdAt, updatedAt}]`
  - `POST /memories` `{content, agent}` → 201 with the memory; same checks and cap as `remember`
  - `PATCH /memories/{id}` `{content?, agent?}` → 200; 404 if missing or not the user's
  - `DELETE /memories/{id}` → 204; 404 likewise

### Config

In `backend/app/config.py`, validated at startup: `chat_history_turns` (10), `memory_max_items` (50), `memory_max_chars` (300). The DB length check mirrors the default; raising the setting moves the constraint in the same migration.

### Privacy, logging, demo

- [PrivacyPage.tsx](../../../../frontend/src/pages/legal/PrivacyPage.tsx): add that earlier messages of a thread are sent to OpenAI with each turn, and that saved memories are stored in Supabase, sent to OpenAI with each chat turn, visible and deletable on `/memories`, and deleted with the account. Update "Last updated".
- Memory content is never logged; logs and Langfuse carry only ids and counts (`history_messages`, `memory_count`, `memory_changes`).
- `app.demo.reset` deletes the demo user's memories and seeds two invented ones (one shared, one finance-tagged) so `/memories` is not empty.

## Success criteria

1. A two-turn follow-up answers with citations in each agent (for example "revenue for AAPL 2023", then "and 2024?" in documents).
2. "Remember that I prefer short answers" saves a memory, shows the notice, and a new thread in another agent answers briefly.
3. A suggested memory is saved only after Save is clicked.
4. A memory tagged `finance` reaches the finance agent and no other.
5. Text in a mail or newsletter can never be saved as a memory without the owner clicking Save.
6. The privacy page describes history and memories.

## Tasks

- [ ] [01 — Thread history](tasks/01-thread-history.md)
- [x] [02 — Memory table, tools and recall](tasks/02-memory-backend.md)
- [x] [03 — Memory API](tasks/03-memory-api.md)
- [ ] [04 — Memory UI, privacy page and demo](tasks/04-memory-ui.md)

01 and 02 can run in parallel; 03 needs 02; 04 needs 02 and 03.

## Open items

- **Rewrite requests.** "Make that shorter" must search again to be cited, or is refused. If annoying, reuse the previous turn's citation rows.
- **Long threads.** Turns past `chat_history_turns` are dropped without a summary.
- **Recall at scale.** If 50 memories is tight, add an embedding column and inject top matches plus all style preferences (approach B).
- **RLS elsewhere.** `user_memories` is the first RLS table; other tables in a separate change.
