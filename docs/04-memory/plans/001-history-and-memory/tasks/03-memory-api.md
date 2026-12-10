# 001/03 — Memory API

## Goal
The frontend can list, create, edit and delete the current user's memories.

## Scope
- `backend/app/api/memories.py`: `GET`, `POST`, `PATCH /{id}`, `DELETE /{id}` (spec Design → Stream parts and UI), registered in `main.py`.

## Acceptance criteria
- Given memories of two users, when `GET /memories` is called, then only the caller's are returned, newest first, with `agent`. (test)
- Given `POST /memories` with valid text and tag, then 201; with empty, over-length, unknown agent, or at the cap, then 422. (test)
- Given `PATCH` on the caller's memory, then text and tag change and `updated_at` moves; on another user's id, then 404. (test)
- Given `DELETE` on the caller's memory, then 204; on another user's id, then 404 and it still exists. (test)

## Dependencies
02.

## Notes
- Implementation plan: [03-memory-api.plan.md](03-memory-api.plan.md).

## Verified

2026-12-10, on `feat/memory` (no PR yet). All (test) criteria are in `tests/api/test_memories_api.py`; the suite passes (1326). In the browser, `POST /memories` returned 201 and `/memories` used GET, PATCH and DELETE.
