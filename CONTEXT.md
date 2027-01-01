# CONTEXT.md

Shared context for developers and agents working on BolSign.

## Purpose
BolSign helps educators and learners dub short educational videos (default up to 2 minutes) into 11 Indian languages while preserving technical terms, letting users review/edit transcripts before generating voice, exporting dubbed MP4 and SRT files, and optionally previewing a beta word-level ISL companion.

## Domain Terms
- **Locked terms**: Technical words (e.g., `array`, `pointer`, `loop`, `function`) preserved in English during translation via `__LOCK_<n>__` placeholders in [backend/app/providers/sarvam.py](backend/app/providers/sarvam.py).
- **Gloss**: Uppercase placeholder slot label mapped from an English/Latin word in [backend/app/services/tokenizer.py](backend/app/services/tokenizer.py). Does **not** represent a verified real ISL sign gesture.
- **Word statuses**:
  - `signed` (displayed as `in vocab` in UI): English/Latin word present in `VOCAB_GLOSSES` (~110 programming terms).
  - `fingerspelled`: English/Latin word not in `VOCAB_GLOSSES` or stop-words.
  - `skipped`: Common English stop-word or empty token.
  - `unsupported`: Contains non-Latin letters (e.g., Devanagari); shown with an explicit notice instead of silently skipped.
- **Review before voice**: Pipeline mode that stops at `awaiting_review` after STT + translation so users can edit text before spending TTS/muxing time via `POST /api/jobs/{id}/voice`.
- **Sample lecture**: Built-in CS101 demo (`demo-arrays-pointers`) in [frontend/src/data/mockDemo.ts](frontend/src/data/mockDemo.ts), used in the landing page `ProductPreview` and as the initial workspace preview. Never attached to uploaded videos.
- **`MOCK_MODE`**: Default safe mode (`true`) with no paid API calls; uploaded videos are validated and steps are marked `skipped`.

## Architecture Summary
Single-repo web app deployed as one container:
- React 19 + Vite SPA (`frontend/`) calls FastAPI (`backend/app/main.py`).
- FastAPI persists jobs, cache, quotas, users, sessions, credit ledger, and payment orders in SQLite (`DATA_DIR/bolsign.db`).
- Background dubbing runs via FastAPI `BackgroundTasks` with `asyncio.to_thread` wrapping `ffmpeg`/`ffprobe`.
- Production container (`Dockerfile`) serves API and built `frontend/dist` from one FastAPI process.

For sequence flow, SQLite tables, and full API reference, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Key Constraints
- **Media limits**: `MAX_UPLOAD_MB` (default `60`), `MAX_VIDEO_SECONDS` (default `120`), allowed extensions `.mp4`, `.mov`, `.webm`.
- **Sarvam AI limits**: sync REST STT capped at 30s (`STT_CHUNK_SECONDS=28.0`), translate capped at 1,000 chars/request, TTS capped at 2,500 chars/request.
- **Edit/quota limits**: `MAX_REDUBS_PER_JOB` (`3`), `MAX_SEGMENTS_PER_JOB` (`120`), `MAX_SEGMENT_TEXT_CHARS` (`1500`), `DAILY_API_CAP` (`250` in `config.py`/`render.yaml`), `DAILY_SPEND_CAP_CREDITS` (`100`).
- **Credits**: `1 credit/min` rounded up (`CREDITS_PER_MINUTE=1`), `3` free starter credits (`NEW_USER_FREE_CREDITS=3`).
- **Retention**: `JOB_RETENTION_MINUTES` (`45`) — cleanup runs lazily on server startup and during `POST /api/jobs` (no background cron).
- **ISL licensing**: No `.sigml` sign assets are bundled until approved under commercial-compatible licences (see [docs/ISL_SIGN_LICENSES.md](docs/ISL_SIGN_LICENSES.md)).

## Current Status
- **Implemented, not verified here**: Backend API, FFmpeg/Sarvam dubbing pipeline, review-before-voice, selective re-dub, MP4/WAV/SRT export, auth + credit ledger, Razorpay test-mode integration, Ask the Video (keyword-overlap), shared tokenizer, landing page, and workspace UI.
- **Stub / Planned**:
  - Real CWASA / `.sigml` ISL avatar rendering (currently a deterministic SVG placeholder rig).
  - `STT_PROVIDER`, `TRANSLATE_PROVIDER`, `TTS_PROVIDER` env vars are read in `config.py` but currently unused.
  - No CI workflow (`.github/workflows/`).
  - No repository licence decided yet.

## Known Gaps & Non-Security Cleanup Items
- `frontend/src/components/Workspace.tsx` is large (~1,319 lines) and mixes upload, playback, transcript editing, and Q&A state.
- `Workspace.tsx` still imports pure helper functions (`tokenizeSegmentWords`, `computeCoverage`) from `frontend/src/data/mockDemo.ts` for client-side live editing.
- `deleteMyAccount()` exists in `frontend/src/lib/api.ts` but has no UI button wired.
- `backend/app/main.py` contains unused `_sample_segments()` and `SIGNED_VOCAB` alias, and uses FastAPI's deprecated `@app.on_event("startup")`.
- `Ask the Video` (`backend/app/services/qa.py` and `frontend/src/lib/askVideo.ts`) is deterministic keyword matching rather than LLM-based Q&A.
- `pytest` is not listed in `backend/requirements.txt`; `frontend/package.json` has no `lint` or `test` scripts.
- `.env.example` differs from `config.py` defaults for `DAILY_API_CAP` (`25` vs `250`) and `PORT` (`10000` vs `8000`).
