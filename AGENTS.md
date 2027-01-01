# AGENTS.md

Instructions for AI coding agents working in `bolsign-video-dubbing-isl`.

## Project Overview
BolSign dubs short educational videos (default max 120s) into 11 Indian languages with editable transcripts, MP4/SRT export, accounts/credits, Razorpay test-mode checkout, transcript Q&A, and an optional beta ISL companion. See [CONTEXT.md](CONTEXT.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Commands
Run from repo root unless noted:

```bash
# Backend dev server (defaults to MOCK_MODE=true, port 8000)
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

# Backend tests (pytest is NOT in backend/requirements.txt)
MOCK_MODE=true pytest -v

# Frontend dev server (port 5173, proxies /api and /health to :8000)
cd frontend && npm run dev

# Frontend type-check + build
cd frontend && npm run build

# Docker image (builds SPA + installs ffmpeg/ffprobe)
docker build -t bolsign .
```

There is no lint script, no frontend test script, and no CI workflow configured.

## Key Paths
- `backend/app/main.py` — FastAPI app, routes, rate limiter, SPA static serving
- `backend/app/config.py` — `Settings`, env parsing, `SUPPORTED_LANGUAGES`
- `backend/app/db.py` — SQLite schema (`init_db`) and ledger/job/cache queries
- `backend/app/models.py` — Pydantic schemas shared across API and DB payloads
- `backend/app/providers/sarvam.py` — Sarvam `saaras:v4`, `mayura:v1`, `bulbul:v4-flash`
- `backend/app/services/pipeline.py` — Dubbing, review-before-voice, and selective re-dub
- `backend/app/services/media.py` — `ffprobe`/`ffmpeg` helpers (blocking; wrap in `asyncio.to_thread`)
- `backend/app/services/payments.py` — Credit math, Razorpay order & HMAC verification
- `backend/app/services/tokenizer.py` — Single source of truth for ISL vocab/stop-words
- `backend/tests/` — 7 pytest modules (`test_security.py`, `test_pipeline.py`, `test_jobs.py`, `test_phase4.py`, `test_product_phase2.py`, `test_product_phase3.py`, `test_hardening_items.py`)
- `frontend/src/components/Workspace.tsx` — Main workspace UI (large: ~1,319 lines)
- `frontend/src/components/AuthCreditsBar.tsx` — Auth modal + Razorpay checkout UI
- `frontend/src/components/ISLAvatarPanel.tsx` — Optional beta placeholder ISL rig
- `frontend/src/lib/api.ts` — Typed fetch wrapper with Bearer token + Blob media loading
- `frontend/src/data/mockDemo.ts` — Sample lecture data + client-side tokenize/coverage helpers

## Conventions & Guardrails
- **Never invent ISL signs** or bundle unlicensed `.sigml` assets. Keep the avatar optional, off by default, and labelled `Beta: word-level signing, not a replacement for an interpreter.`
- **Never attach sample data** (`SAMPLE_LECTURE_SEGMENTS`) to a user's uploaded video.
- **Never cache media URLs across jobs**; `cache` stores transcript segments only.
- **Keep `ffmpeg`/`ffprobe` non-blocking** in async routes/tasks using `asyncio.to_thread`.
- **Single source of truth**: backend `tokenizer.py` serves `/api/lexicon`; frontend `islLexicon.ts` hydrates from it when online.
- **Unused config**: `STT_PROVIDER`, `TRANSLATE_PROVIDER`, `TTS_PROVIDER` exist in `config.py`, `.env.example`, and `render.yaml` but are currently unused.
- **Secrets**: Never commit `.env` or real keys. Razorpay is test-mode only (`rzp_test_...`).
- **Verification**: Do not claim a command or feature was verified unless you actually ran it. Keep live API tests mocked.
- **Docs**: Keep facts in one place and link elsewhere; update `docs/ARCHITECTURE.md` if endpoints or tables change.

## Things Not To Touch Without Approval
- Policy docs under `docs/` (`PRIVACY_POLICY.md`, `TERMS_OF_SERVICE.md`, `REFUND_POLICY.md`)
- `docs/ISL_SIGN_LICENSES.md` licence matrix claims
- `render.yaml` disk mount / env defaults
- Credit ledger uniqueness constraint (`idx_ledger_reason_ref`) and idempotent refund logic
- No licence has been chosen for this repo — do not add a `LICENSE` file or claim one.

## Keeping docs current

Before starting a task, read CONTEXT.md.

Before finishing a task that changes the code, update the affected docs
in the same commit:

| If you changed | Update |
| --- | --- |
| Features, status, known gaps, constraints, domain terms | CONTEXT.md |
| Build/run/test commands, conventions, key paths | AGENTS.md |
| API, database schema, job pipeline | docs/ARCHITECTURE.md |
| Setup or user-facing behaviour | README.md |
| Environment variables | .env.example |

Rules
- Edit the existing line instead of appending a new one. Delete what is no longer true.
- CONTEXT.md describes the project as it is now. It is not a change log; git is.
- Mark a feature "verified" only if you ran it. Otherwise "implemented, not verified".
- Never write secrets or unfixed security issues into any doc.
- Keep AGENTS.md under 150 lines and CONTEXT.md under 100.
- Don't change the "Things not to touch" rules or this section without asking.
- If nothing needs updating, say "Docs: no change needed" in your final reply.
