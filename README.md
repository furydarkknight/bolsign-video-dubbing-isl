# BolSign

> **Any lecture, in your language, whether you listen to it or watch it signed.**

BolSign is a web application for dubbing short educational videos (up to 2 minutes by default, configurable via `MAX_VIDEO_SECONDS`) into 11 Indian languages, with editable transcripts before voicing, downloadable dubbed MP4 + SRT captions, accounts with a credit ledger, transcript Q&A, and an optional beta Indian Sign Language (ISL) companion.

> **Verification status**: The features listed below are **implemented, not verified in this environment** (`pytest`, `node`/`npm`, and backend dependencies were not installed when these docs were updated). See [CONTEXT.md](CONTEXT.md) for current gaps and planned work.

## Features (Implemented, Not Verified)

- **Upload & Validation**: MP4/MOV/WebM uploads with streaming size limit (`MAX_UPLOAD_MB`), `ffprobe` duration check (`MAX_VIDEO_SECONDS`), rights-confirmation checkbox, and background processing (`POST /api/jobs` → `202`).
- **11 Indian Languages**: `en-IN`, `hi-IN`, `bn-IN`, `ta-IN`, `te-IN`, `mr-IN`, `gu-IN`, `kn-IN`, `ml-IN`, `pa-IN`, `od-IN`.
- **Dubbing Pipeline**: FFmpeg mono 16 kHz audio extraction, silence-aware chunking (`STT_CHUNK_SECONDS`), Sarvam `saaras:v4` STT (word timestamps grouped into short sentences), `mayura:v1` translation with locked technical terms, `bulbul:v4-flash` TTS, `atempo` timing fit, WAV merge, and MP4 mux (`-c:v copy -c:a aac`).
- **Review Before Voicing & Selective Re-dub**: Jobs can pause at `awaiting_review` before TTS/muxing (`POST /api/jobs/{id}/voice`). Edits trigger selective re-translation/TTS (`POST /api/jobs/{id}/redub`), rebuild the MP4 when the original upload is still present, and cache-bust media URLs (`?v=`).
- **Outputs**: Authenticated dubbed audio (`WAV`) and video (`MP4`) downloads plus client-side `.srt` export.
- **Accounts & Credits**: Salted `scrypt` password hashing, DB-backed bearer sessions, per-user job ownership, immutable SQLite credit ledger (`1 credit/min` rounded up, `3` free starter credits), automatic idempotent refund on job failure, and global daily API/credit caps.
- **Razorpay (test mode only)**: Order creation, Checkout signature verification, and raw-body webhook handling are implemented for test keys (`rzp_test_...`), **not verified live**. Works as a mock order when `MOCK_MODE=true` and keys are absent.
- **Ask the Video**: Deterministic keyword-overlap Q&A strictly grounded in transcript segments with clickable timestamp citations.
- **Optional ISL Companion (Beta)**: Off by default behind a Show/Hide toggle. Uses a deterministic placeholder rig bound to ~110 English/Latin programming vocabulary slots and marks non-Latin words `unsupported`. No `.sigml` sign files are bundled yet; see [docs/ISL_SIGN_LICENSES.md](docs/ISL_SIGN_LICENSES.md).

## Quick Start

Default `MOCK_MODE=true` runs without Sarvam or Razorpay keys.

```bash
# Backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cp .env.example .env
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Vite runs on `http://localhost:5173` and proxies `/api` and `/health` to `http://localhost:8000`.

### Tests & Build

```bash
# Backend tests (pytest is not listed in backend/requirements.txt)
pip install pytest
MOCK_MODE=true pytest -v

# Frontend production build
cd frontend && npm run build
```

No lint or frontend test scripts are currently configured in `frontend/package.json`.

### Docker

The multi-stage [Dockerfile](Dockerfile) builds the frontend, installs `ffmpeg` and `ffprobe`, and serves both API and SPA from FastAPI on port `10000`. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for Render Blueprint details.

## Configuration

See [.env.example](.env.example) for all environment variables and defaults. Note that `STT_PROVIDER`, `TRANSLATE_PROVIDER`, and `TTS_PROVIDER` are currently **unused**.

## Project Layout

```text
backend/
  app/
    main.py            # FastAPI routes, middleware, SPA serving
    config.py          # Env-backed Settings and SUPPORTED_LANGUAGES
    db.py              # SQLite schema and query/ledger helpers
    models.py          # Pydantic request/response models
    providers/         # Provider ABCs and Sarvam AI client
    services/          # Auth, cleanup, media (FFmpeg), payments, pipeline, QA, tokenizer
  requirements.txt
  tests/               # pytest suite (7 test modules)
frontend/
  src/
    App.tsx            # Landing/workspace switch and health check
    components/        # Landing sections, Workspace, AuthCreditsBar, ISLAvatarPanel
    data/              # Language list, placeholder ISL lexicon, sample lecture helpers
    lib/               # API client, transcript QA fallback, SRT exporter
    types.ts
  package.json
  vite.config.ts
docs/                  # Architecture/API, deployment, licences, policies
Dockerfile
render.yaml
```

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System flow, SQLite schema, and API reference
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — Local, Docker, Render, and Razorpay webhook setup
- [docs/ISL_SIGN_LICENSES.md](docs/ISL_SIGN_LICENSES.md) — Candidate CWASA / SiGML / dataset licence matrix
- [CONTEXT.md](CONTEXT.md) — Domain terms, constraints, current status, and known gaps
- [AGENTS.md](AGENTS.md) — Instructions for AI coding agents
- Policies: [Privacy](docs/PRIVACY_POLICY.md) · [Terms](docs/TERMS_OF_SERVICE.md) · [Refunds](docs/REFUND_POLICY.md)

## Limitations

- `ffmpeg` and `ffprobe` are required for live media probing, extraction, merging, and MP4 muxing (installed in `Dockerfile`).
- No commercially approved `.sigml` sign assets are bundled; the ISL avatar stays off by default.
- No CI workflow is configured yet.
- Licence: not yet decided for this repository.
