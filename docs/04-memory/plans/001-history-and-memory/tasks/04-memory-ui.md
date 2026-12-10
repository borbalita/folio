# 001/04 — Memory UI, privacy page and demo

## Goal
The owner sees memory changes in chat, saves suggestions with one click, and manages memories on `/memories`.

## Scope
- `MessageList`: memory notice line and suggestion card (Save → `POST /memories`, Dismiss).
- `/memories` page with inline edit of text and tag, delete, empty state; sidebar footer link in every agent.
- `PrivacyPage.tsx` section on thread history and memories, "Last updated".
- `app.demo.reset`: delete the demo user's memories, seed two invented ones (one shared, one `finance`).
- `docs/04-memory/overview.md`; mark `docs/04-memory/spec.md` superseded.

## Acceptance criteria
- Given the demo user says "remember that I prefer short answers" in documents, then a "Saved to memory" line appears, survives a reload, and a new news thread answers briefly. (browser)
- Given a suggestion card, when Dismiss is clicked, then nothing is saved; when Save is clicked, then the memory is on `/memories`. (browser)
- Given `/memories`, when a memory's text and tag are edited and another is deleted, then the list reflects both after reload, and the next chat follows the change. (browser)
- Given a memory tagged `finance`, when asked "what do you remember about me?" in email and in finance, then only finance mentions it. (browser)
- Given `/privacy`, then it describes history sent to OpenAI and stored memories, with today's "Last updated". (browser)
- Given `uv run python -m app.demo.reset`, then the demo user has exactly the two seeded memories. (test)
- `pnpm exec tsc -b --noEmit` and `pnpm lint` pass. (test)

## Dependencies
02, 03.

## Notes
- Implementation plan: [04-memory-ui.plan.md](04-memory-ui.plan.md)
