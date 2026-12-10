# Memory — overview

What the four chat agents (documents, email, news, finance) remember today and why it works the way it does. The design and its decisions are in [plan 001](plans/001-history-and-memory/README.md). The Phone personas have no memory.

## Thread history

Each turn sends the thread's earlier turns to the model, so "and 2024?" has its context.

- Read from `chat_messages` before the current turn is saved ([history.py](../../backend/app/chat/history.py)); the client's `messages` array is used only for the latest user text.
- The last `chat_history_turns` user/assistant pairs (default 10; `0` turns history off). Older turns are dropped without a summary.
- Text only: tool calls, tool results and citations are left out. The model sees what the owner saw, so old passage ids are unavailable and a follow-up must search again to cite.
- Failed turns are not saved and so are not in history. Canned grounding replies are.

## Long-term memory

Short notes the owner wants kept across threads: preferences ("keep it short") and standing facts ("my accountant is Anna").

**What is stored.** One row per memory in `user_memories`: the text (1–300 characters), an optional agent tag (null means every agent), the thread it came from, and created/updated times. At most 50 per user. The same text again, ignoring case and spacing, only moves the existing memory to the top. Rows go with the user (cascade); RLS is on with no policies, so only the backend's service role reads them.

**How it is written.** Nothing is saved silently.

| Way | What happens |
|---|---|
| "Remember that …" in any chat | The agent calls `remember`; a "Saved to memory: …" line appears under the reply. |
| "Forget that" / "change it to …" | `forget` / `update_memory`; "Removed from memory" / "Updated memory" line. |
| The agent notices a lasting fact in the owner's words | `suggest_memory` writes nothing and shows a card with the exact text and tag. Save stores it (`POST /memories`); Dismiss hides it for this page view. At most one per turn. |
| `/memories` page | List newest first; edit text and tag; delete. Linked from every agent's sidebar footer. |

The notice lines and suggestion cards are `data-memory` and `data-memory-suggestion` parts, stored with the assistant message, so they survive a reload.

**Recall.** Each turn loads the owner's memories that are shared or tagged for this agent, newest first, and adds them to the instructions as `What the owner has asked you to remember:` with one `- [<id>] <text>` line each. No memories, no block. The whole list goes in every turn: a standing preference rarely matches the question's words, which is why embeddings and a search tool were rejected.

## Injection guard

A memory is in every future prompt, so stored text must never write one. `remember` and `update_memory` are refused ("Call remember before reading stored content") once anything in the turn read content the owner didn't type:

- every documents, email, news and finance read tool sets `deps.read_stored_content`;
- a news thread opened from a story sets it before the run, because the newsletter titles are in the prompt;
- a native tool call (the news agent's web search) in the run counts too.

`forget` is always allowed: it can only remove. `suggest_memory` is allowed at any time because the owner sees the exact text and must click Save. So text in a mail or newsletter can reach memory only through that click.

## Grounding exception

Memories are context, not evidence: they are never cited, and factual claims still need citations from this turn. One rule was added to the grounders: an answer with no citations and `insufficient_evidence` false passes when the turn saved, changed, removed or suggested a memory (`deps.memory_changes` non-empty). That lets "Got it, I'll keep answers short" through. Every other rule is unchanged.

## Privacy and logging

Memory text and history are never logged. Logs and Langfuse carry only counts: `history_messages`, `memory_count`, `memory_changes`. The [privacy page](../../frontend/src/pages/legal/PrivacyPage.tsx) says that earlier messages of a chat and saved memories go to OpenAI with each message, that memories are stored in Supabase, visible and deletable on `/memories`, and deleted with the account.

## Demo

`uv run python -m app.demo.reset` deletes the demo user's memories and seeds two invented ones, one shared and one tagged `finance`, so `/memories` is not empty and the finance-only tag can be shown.

## Config

In `backend/app/config.py`: `chat_history_turns` (10), `memory_max_items` (50), `memory_max_chars` (300). The table's length check mirrors `memory_max_chars`; change both together.

## Deferred

- **Summaries of long threads.** Turns past `chat_history_turns` are dropped.
- **Rewrite requests** ("make that shorter") must search again to cite, or are refused. Reusing the previous turn's citation rows is the fix if this annoys.
- **Recall at scale.** If 50 memories is tight: an embedding column, top matches plus all style preferences.
- **Automatic extraction** from every turn, and searching past threads.
- **Phone personas** have no memory.
- **Finance merchant corrections** stay structured data in `transactions`, not prompt memory.
- **RLS policies on other tables**: `user_memories` is the first RLS table.
