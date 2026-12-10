# 001/01 — Thread history

## Goal
Every agent sees the thread's recent turns, so follow-ups work, typed or spoken.

## Scope
- `backend/app/chat/history.py` `load_history`, text-only conversion, trimming to `chat_history_turns`.
- `_ChatAgent.run(user_text, deps, history)`; all four `run_*_agent` pass `message_history`.
- `chat_history_turns` in `config.py`.
- "Earlier turns are context only; search again" in all four `instructions.md`.
- Langfuse `history_messages` count.

## Acceptance criteria
- Given stored user and assistant rows, when loaded, then they become `ModelRequest`/`ModelResponse` in order with text only (no tool or citation parts). (test)
- Given 15 pairs and `chat_history_turns = 10`, when loaded, then the last 10 pairs are kept; given `0`, then none. (test)
- Given a client payload with extra or altered messages, when a turn runs, then history comes from the database. (test)
- Given an email turn, when sent, then the date prefix is on the current prompt only. (test)
- Given history is set, when an agent runs, then its static instructions are still sent. (test)
- Given an answer citing an id retrieved only in an earlier turn, when grounded, then it is refused. (test)
- Given the demo user, when "revenue for AAPL 2023" then "and 2024?" is asked in documents, and a two-turn follow-up in email, news and finance, then each second answer fits the first and is cited. (browser)

## Dependencies
None.

## Notes
- Implementation plan: [01-thread-history.plan.md](01-thread-history.plan.md)
