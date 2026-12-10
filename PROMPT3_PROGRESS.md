# AccessLearn Prompt 3 Progress Tracker

## Project Location
`C:\Users\Manya S\.gemini\antigravity\scratch\accesslearn`

## Phase Status
- [x] **Phase 0 — Inspect**: Inspected frontend (`App.tsx`, `Sidebar.tsx`), backend (`.env`, `main.py`, `db_models.py`, `storage.py`, `gemini_service.py`), Alembic (`0002_users_and_outputs` head), and verified live PostgreSQL (`accesslearn`) + live Gemini (`gemini-3.5-flash-lite`) connectivity.
- [ ] **Phase 1 — Chat foundation**: Add chat DB migration, backend chat APIs, AI Chat sidebar tab, and live Gemini text chat UI.
- [ ] **Phase 2 — Document-aware chat**: Add PDF/PPTX/DOCX attachments directly inside chat with persistent conversation context and bounded excerpt retrieval.
- [ ] **Phase 3 — Persistent history**: Auto-titles, newest-first list, search by title & message content, rename, delete with confirmation, user isolation.
- [ ] **Phase 4 — Voice**: Live Voice Chat (continuous speech recognition + spoken output + mute/end) and Record/Upload Audio (MediaRecorder + file upload + Gemini STT transcription + reply + optional spoken playback).
- [ ] **Phase 5 — Dashboard improvements**: Fix sidebar scrolling (`h-screen` independent main scroll) and polish AI Chat responsive UX.
- [ ] **Phase 6 — Complete testing**: Run backend tests, real Gemini chat/doc/voice tests, frontend build, and live UI/API verification.

## Verified Environment (Phase 0)
- PostgreSQL: `127.0.0.1:5432/accesslearn` connected (`alembic` at `0002_users_and_outputs`).
- Gemini: `gemini-3.5-flash-lite` responded `ACCESSLEARN_GEMINI_OK`.
- Identified bug to fix in Phase 5: `App.tsx` uses `min-h-screen` with `lg:static` sidebar instead of `h-screen overflow-hidden` + independent `<main>` scroll container.

## Next Task
Implement PostgreSQL chat schema (`0003_chat_and_voice.py`), chat storage/routes, and Gemini chat + title + audio transcription helpers.
