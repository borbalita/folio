# 001/01 — Thread history: implementation plan

Task: [01-thread-history.md](01-thread-history.md). Design: spec [README](../README.md) → Decisions, Design → Thread history.

## Steps

1. **Config.** `chat_history_turns: int = Field(default=10, ge=0)` in `backend/app/config.py`. Test: default 10, `0` allowed, negative rejected.
2. **`backend/app/chat/history.py`.**
   - `history_from_rows(rows, turns) -> list[ModelMessage]`: pairs each user row with the assistant row after it, keeps the last `turns` pairs, maps user text to `ModelRequest([UserPromptPart])` and assistant text to `ModelResponse([TextPart])`. Text comes from the stored message's `text` parts (or `content`); data parts (citations, cards) are dropped.
   - `load_history(thread_id)`: `chats.list_messages` → `history_from_rows(rows, settings.chat_history_turns)`; returns `[]` without a query when turns is 0.
   - Shared text extraction: `message_text(message)` in `app/chat/messages.py`, reused by `extract_latest_user_text`.
3. **Orchestrator.** `run_turn` loads history (via `asyncio.to_thread`) before the agent runs, so before the turn is saved. `_ChatAgent.run(user_text, deps, history)`; every `run_*_agent(prompt, deps, history)` passes `message_history=history`. Date and story prefixes stay on the current prompt. Turn span metadata gains `history_messages` (success and grounding-failure paths).
4. **Instructions.** Each of the four `instructions.md` gets one line: earlier turns are context only; search again for any claim, including follow-ups.
5. **Tests (written first).**
   - `tests/chat/test_history.py`: rows → request/response in order, text only; 15 pairs with 10 → last 10; 0 → none, no query.
   - `tests/chat/test_orchestrator.py`: history comes from the DB, not the client payload; an id cited only in an earlier turn is refused; span carries `history_messages`.
   - `tests/email_assistant/test_turn.py`: date prefix on the current prompt only.
   - `tests/chat/test_agent_history.py`: with `FunctionModel`, each of the four agents sends the history and still sends its static instructions.
   - Existing fakes of `run_*_agent` / `agent.run` and `_patch` helpers take the new argument and stub `chats.list_messages`.
6. `uv run pytest -m "not integration"`, `uv run ruff check .`, commit.

Out of scope here: the `(browser)` criterion (main session), privacy page (task 04 per spec).
